#!/usr/bin/env bash
# Starts the backend image next to a throwaway Postgres and checks what has gone wrong in real life before.
# The same script runs on a laptop and in CI, so "CI is green" means "this works for you too".
#
#   backend/scripts/smoke_test_image.sh <image> [expected-version]
#
# expected-version is the git commit the image was built from; /health must report it.
# Needs: docker, curl. Needs no secrets and no internet access for the app itself (no LLM or Supabase call is made).
set -euo pipefail

IMAGE="${1:?usage: $0 <image> [expected-version]}"
EXPECTED_VERSION="${2:-}"
POSTGRES_IMAGE="${POSTGRES_IMAGE:-postgres:17-alpine}"

NAME="qa-smoke-$$"
NETWORK="$NAME-net"
KEY="smoke-test-key"
DB_URL="postgresql://postgres:postgres@$NAME-pg:5432/postgres"
# The app reads an Anthropic key at import time but makes no call during these checks, so any value will do
LLM_ENV_ARGS=(-e "ANTHROPIC_API_KEY=smoke-test-not-a-real-key")
APP_ENV_ARGS=(-e "DATABASE_URL=$DB_URL" -e "QA_API_KEY=$KEY" "${LLM_ENV_ARGS[@]}")

fail() { echo "FAIL: $*" >&2; exit 1; }
pass() { echo "ok:   $*"; }

cleanup() {
  local status=$?
  if [ "$status" -ne 0 ] && docker inspect "$NAME-app" >/dev/null 2>&1; then
    echo "--- backend container log (last 40 lines) ---" >&2
    docker logs "$NAME-app" 2>&1 | tail -40 >&2 || true
  fi
  docker rm -f "$NAME-app" "$NAME-pg" >/dev/null 2>&1 || true
  docker network rm "$NETWORK" >/dev/null 2>&1 || true
  exit "$status"
}
trap cleanup EXIT

http_code() { curl -s -o /dev/null -w '%{http_code}' "$@"; }

# 1. The browser works. A missing system library shows up here, not in the middle of a customer's test run.
docker run --rm -i --entrypoint python "$IMAGE" - <<'PY' || fail "headless Chromium could not take a screenshot in this image"
import asyncio
from playwright.async_api import async_playwright

async def main():
    async with async_playwright() as p:
        browser = await p.chromium.launch(headless=True, args=["--disable-dev-shm-usage"])
        page = await browser.new_page()
        await page.set_content("<h1>smoke</h1>")
        assert len(await page.screenshot()) > 1000
        await browser.close()

asyncio.run(main())
PY
pass "headless Chromium takes a screenshot"

# 2. A production container with no API key must refuse to start instead of running open to the internet.
if output=$(docker run --rm -e "DATABASE_URL=$DB_URL" "${LLM_ENV_ARGS[@]}" "$IMAGE" 2>&1); then
  fail "the container started without QA_API_KEY"
fi
grep -q "QA_API_KEY" <<<"$output" || fail "it stopped without QA_API_KEY, but not for the expected reason: $output"
pass "refuses to start without QA_API_KEY"

# 3. A real Postgres, as in production (Supabase is Postgres)
docker pull -q "$POSTGRES_IMAGE" >/dev/null
docker network create "$NETWORK" >/dev/null
docker run -d --name "$NAME-pg" --network "$NETWORK" -e POSTGRES_PASSWORD=postgres "$POSTGRES_IMAGE" >/dev/null
for _ in $(seq 1 30); do
  # -h 127.0.0.1 asks over TCP: during first-time setup Postgres only listens on a local socket
  docker exec "$NAME-pg" pg_isready -h 127.0.0.1 -U postgres >/dev/null 2>&1 && break
  sleep 1
done
docker exec "$NAME-pg" pg_isready -h 127.0.0.1 -U postgres >/dev/null 2>&1 || fail "Postgres did not start"

# 4. The backend starts against it (creates its tables, takes the single-instance lock) and answers
docker run -d --name "$NAME-app" --network "$NETWORK" -p 127.0.0.1::8000 "${APP_ENV_ARGS[@]}" "$IMAGE" >/dev/null
BASE="http://127.0.0.1:$(docker port "$NAME-app" 8000/tcp | head -1 | sed 's/.*://')"
for _ in $(seq 1 60); do
  [ "$(docker inspect -f '{{.State.Running}}' "$NAME-app")" = "true" ] || fail "the backend stopped during startup"
  curl -fsS "$BASE/health" >/dev/null 2>&1 && break
  sleep 2
done
body=$(curl -fsS "$BASE/health") || fail "the backend never answered /health"
pass "starts against Postgres and answers /health: $body"

if [ -n "$EXPECTED_VERSION" ]; then
  grep -Eq "\"version\" *: *\"$EXPECTED_VERSION\"" <<<"$body" || fail "/health reports a different version than $EXPECTED_VERSION"
  pass "/health reports the expected version"
fi

# 5. The API key is enforced
[ "$(http_code "$BASE/stats")" = "401" ] || fail "/stats without a key did not return 401"
[ "$(http_code -H 'X-API-Key: wrong' "$BASE/stats")" = "401" ] || fail "/stats with a wrong key did not return 401"
[ "$(http_code -H "X-API-Key: $KEY" "$BASE/stats")" = "200" ] || fail "/stats with the right key did not return 200"
pass "API key enforced: no key 401, wrong key 401, right key 200"

# 6. A second backend on the same database must refuse (live state is in memory, so only one may run)
if output=$(docker run --rm --network "$NETWORK" -e INSTANCE_LOCK_WAIT_SECONDS=3 "${APP_ENV_ARGS[@]}" "$IMAGE" 2>&1); then
  fail "a second backend started on the same database"
fi
grep -q "already running" <<<"$output" || fail "the second backend stopped, but not because of the instance lock: $output"
pass "a second backend on the same database refuses to start"

# 7. A stop signal ends it cleanly (this is how a deploy replaces a running task)
docker stop -t 20 "$NAME-app" >/dev/null
[ "$(docker inspect -f '{{.State.ExitCode}}' "$NAME-app")" = "0" ] || fail "the backend did not exit cleanly on a stop signal"
pass "stops cleanly on a stop signal"

echo "All smoke checks passed for $IMAGE"

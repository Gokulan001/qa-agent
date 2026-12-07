#!/usr/bin/env bash
# Starts or stops the deployed backend from your terminal, by running the "Start or stop the backend" workflow
# and waiting for it to finish. Needs the GitHub CLI (gh), signed in with access to this repository.
#
#   backend/scripts/backend-power.sh start    # about 2 minutes; prints the backend address when it answers
#   backend/scripts/backend-power.sh stop     # about 1 minute; stops the billing
set -euo pipefail

action="${1:-}"
if [ "$action" != "start" ] && [ "$action" != "stop" ]; then
  echo "Usage: $0 start|stop" >&2
  exit 1
fi

workflow="backend-power.yml"
previous=$(gh run list --workflow "$workflow" --limit 1 --json databaseId --jq '.[0].databaseId // 0')

gh workflow run "$workflow" --ref main -f action="$action"

# The new run takes a few seconds to appear; wait for one newer than the last
run=""
for _ in $(seq 1 20); do
  run=$(gh run list --workflow "$workflow" --limit 1 --json databaseId --jq '.[0].databaseId // 0')
  [ "$run" != "$previous" ] && break
  sleep 3
done
[ "$run" != "$previous" ] || { echo "The workflow did not start. Check the Actions tab." >&2; exit 1; }

echo "Running ($action): $(gh run view "$run" --json url --jq .url)"
gh run watch "$run" --exit-status > /dev/null

if [ "$action" = "start" ]; then
  echo "The backend is up at $(gh variable get BACKEND_URL). Remember to run: $0 stop"
else
  echo "The backend is stopped. Nothing is running or billing."
fi

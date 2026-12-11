# Deployment

How the backend is packaged, how it ships, and how to turn the pipeline on. In short: the backend is a Docker image (headless Chromium, non-root, one worker) that GitHub Actions builds, smoke-tests and deploys to **AWS ECS Fargate (ARM64)**, with run history and screenshots on **Supabase** (Postgres + Storage). The dashboard is a Next.js app on **Vercel** that runs on built-in mock data by default, so it keeps working while the backend is switched off.

**Contents:** [Docker](#docker) · [Running more than one instance](#running-more-than-one-instance) · [CI/CD](#cicd) · [Turning the deploy on](#turning-the-deploy-on) · [Start and stop](#start-and-stop) · [Not covered yet](#not-covered-yet)

---

## Docker

```bash
cd backend
docker build -t qa-agent-backend .
docker run --rm -p 8000:8000 --env-file .env -e QA_API_KEY=<key> qa-agent-backend
```

The image runs headless Chromium as a non-root user, with `APP_ENV=production`, so `DATABASE_URL` and `QA_API_KEY` must be set or it exits at startup. Secrets are never baked into the image: `.env` is excluded by `.dockerignore` and values are supplied when the container starts. `docker run --env-file` keeps quotes and inline `# comments` as part of a value, so write each `.env` line as plain `NAME=value`. It also passes an empty `NAME=` line on as an empty value that replaces the image's own setting: an empty `APP_ENV=` would turn the production checks off, so leave `APP_ENV` out of that file (it is commented out in `.env.example`). A local `docker build` uses the machine's own CPU architecture (arm64 on Apple Silicon). CI builds arm64 too, on a native ARM runner, so the Fargate task must be set to ARM64 (see [CI/CD](#cicd)). Inside a container `localhost` is the container itself, so point `FLAVORJET_URL` at a deployed FlavorJet.

**Verified in a container (Docker Desktop, real Supabase):** it refuses to start without a key, rejects a second instance on the same database, stops gracefully, and a replacement container sees the previous container's runs and can retry an errored run from its checkpoint. A full run ran headless, saved its screenshots to Storage (none on the container's disk) and paused for review, including after the container sat idle for 5 minutes.

---

## Running more than one instance

Run **one** backend at a time, and **one** worker (the Dockerfile does this). Live runs, SSE streams and the "already being retried" guards live in the process's memory, and the startup sweep marks every RUNNING run as an Agent error, so a second backend on the same database would break the first one's runs. With `DATABASE_URL` set, a Postgres advisory lock enforces this: a second backend waits `INSTANCE_LOCK_WAIT_SECONDS`, then exits with a clear message, and the lock is released the moment the first one stops, crashed or not. When deploying, set the service's desired count to 1, and prefer "stop the old task, then start the new one" over a rolling update.

---

## CI/CD

**CI** (continuous integration) builds and tests every change automatically before it can be merged. **CD** (continuous delivery) ships a change that passed CI. Both run on GitHub Actions; the workflow files are in [`.github/workflows/`](../.github/workflows).

```text
pull request ──▶ ci.yml
                  ├─ backend tests
                  ├─ frontend lint + build
                  └─ backend image builds and starts      (all must pass to merge)

merge to main ──▶ deploy.yml
                  ├─ ci.yml again, on the merged commit
                  ├─ backend:   check the AWS setup ─▶ build image ─▶ smoke-test it
                  │             ─▶ push to ECR ─▶ deploy to ECS
                  │             (if a task is running: check the live service,
                  │              roll back if it fails)
                  └─ dashboard: deploy to Vercel (optional, see below)
```

| File | What it does |
|------|--------------|
| [`ci.yml`](../.github/workflows/ci.yml) | Backend: install the pinned packages, `pip check`, run the offline tests. Frontend: `npm ci`, lint, build (which also type-checks). Image: build the Docker image and run [`backend/scripts/smoke_test_image.sh`](../backend/scripts/smoke_test_image.sh) on it. Runs on every pull request, and is called by `deploy.yml`. |
| [`deploy.yml`](../.github/workflows/deploy.yml) | Runs on a push to `main` and does nothing unless `ci.yml` passed on that commit. Never runs two deploys at once. Deploying the backend and deploying the dashboard each have an on/off switch (below). |
| [`backend-power.yml`](../.github/workflows/backend-power.yml) | Run by hand (*Run workflow*): sets the ECS service to 1 task (start) or 0 (stop). See [Start and stop](#start-and-stop). |
| [`dependabot.yml`](../.github/dependabot.yml) | Configured for monthly pull requests for GitHub Actions, npm packages and the Docker base image, and currently paused (`open-pull-requests-limit: 0`): dependencies are upgraded by hand. Python is excluded on purpose (see [Updating dependencies](configuration.md#updating-dependencies)). |
| [`backend/scripts/smoke_test_image.sh`](../backend/scripts/smoke_test_image.sh) | Starts the image next to a throwaway Postgres and checks: headless Chromium takes a screenshot, the container refuses to start without `QA_API_KEY`, `/health` answers with the right version, the API key is enforced, a second backend on the same database refuses to start, and a stop signal ends it cleanly. It needs no secrets, and runs the same on a laptop: `backend/scripts/smoke_test_image.sh <image> [expected-version]`. |

### How a deploy stays safe

- **The tag is the commit.** The image is tagged with the git commit it was built from (no `latest`). `/health` reports that commit as `version`, and after a deploy the pipeline waits until the live service reports the new one. "ECS says stable" is not enough, because the old task can still be the one answering.
- **The exact image that is published is the one that was smoke-tested**, not a similar one built earlier.
- **Checked before anything is built.** A first job reads the AWS side (the service's replace-not-overlap setting, a container with the expected name, CPU architecture ARM64, Fargate, an execution role, a `https://` `BACKEND_URL`) and stops in about a minute with a plain message if something is off, before an image is built or published.
- **Safe to re-run.** Image tags are immutable, so a re-run of a deploy that failed late reuses the image already published for that commit instead of failing on the push.
- **One task at a time.** The backend keeps live runs in memory (see [Running more than one instance](#running-more-than-one-instance)), so ECS must stop the old task before starting the new one (`minimumHealthyPercent=0`, `maximumPercent=100`). The deploy refuses to run against a service set up differently. The price is about a minute or two without the API during a deploy.
- **Rollback.** If the deploy or the live check fails, the service is pointed back at the previous task definition, and the run still ends red. With the ECS deployment circuit breaker on, ECS also rolls back by itself when a new task cannot start.
- **No AWS password in the repository.** The pipeline uses the access keys of a dedicated IAM user (`github-deployer`), stored as encrypted GitHub secrets (`AWS_ACCESS_KEY_ID`, `AWS_SECRET_ACCESS_KEY`). OIDC, which avoids long-lived keys, was not available on this account's AWS Free plan. The user's policy allows only: push to one ECR repository, register task definitions, update one ECS service, and pass one role to ECS. Delete the user and its key when the project ends.
- **Least privilege.** Jobs get read-only repository access.

### CI is mandatory on `main`

Branch protection (*Settings > Branches*) requires a pull request and these three checks to pass before anything is merged: `Backend tests`, `Frontend lint and build` and `Backend image builds and starts`. It applies to admins too, and force pushes to `main` and deleting it are blocked. No approving review is required, because this is a one-person project; raise it there if that changes. Optionally add a *required reviewer* to the `production` environment (*Settings > Environments*) so every deploy waits for your approval.

### Rolling back by hand

Revert the commit on `main` (a normal deploy of the older code), or re-run the *Deploy* workflow of an older commit from the Actions tab.

---

## Turning the deploy on

Until then the deploy jobs are skipped, and the run summary says which parts are off. Variables are under *Settings > Secrets and variables > Actions*.

### Backend on AWS

One-time setup, then set the variable `AWS_DEPLOY_ENABLED` to `true`:

1. An ECR repository with *tag immutability* on, and the variables `ECR_REPOSITORY`, `AWS_REGION`. Add a lifecycle policy that expires old images (for example keep the newest 3), because every deploy adds an image and registry storage is billed.
2. An ECS cluster and a Fargate service with **one** task, `runtimePlatform` **ARM64** (CI builds an arm64 image; a mismatch fails with `exec format error`), deployment `minimumHealthyPercent` 0 and `maximumPercent` 100, and the deployment circuit breaker with rollback on. The task definition holds everything the pipeline does not touch: CPU and memory, the secrets from SSM Parameter Store, `/qa-agent/*` (`ANTHROPIC_API_KEY`, `DATABASE_URL`, `QA_API_KEY`, `SUPABASE_*`, `JIRA_*`, `TEST_*`, `LANGCHAIN_*`), `CORS_ORIGINS` (the dashboard's address) and the FlavorJet address. Variables: `ECS_CLUSTER`, `ECS_SERVICE`, `ECS_CONTAINER` (the container's name in the task definition), `BACKEND_URL` (the public `https://` address).
3. An IAM user `github-deployer` with the narrow policy described above and one access key, saved as the GitHub secrets `AWS_ACCESS_KEY_ID` and `AWS_SECRET_ACCESS_KEY`. `BACKEND_URL` has to be set before the first deploy.
4. A public `https://` address for the backend. A Fargate task gets a new IP every time it starts and the dashboard (served over `https`) cannot call a plain `http` IP. So a second container in the task, `ngrok`, connects out to ngrok and ngrok serves the account's free permanent address (`https://<name>.ngrok-free.app`, shown under *Domains* in the ngrok dashboard) to it. Its auth token is kept in SSM like the other secrets, and nothing listens on the internet directly, so the task's security group needs no inbound rule. Free-plan limits (as of December 2026): 20,000 requests and 1 GB of transfer a month, and a warning page for browser API calls, which is why the dashboard's API client sends `ngrok-skip-browser-warning`. (A custom domain with a Cloudflare Tunnel avoids both, for about $1-14 a year.)

### Dashboard on Vercel

The dashboard currently deploys through Vercel's own GitHub integration (every push to `main` is built by Vercel), and the pipeline's Vercel job is switched off. To let the pipeline deploy it instead, so it only ships after CI passes, set the variable `VERCEL_DEPLOY_ENABLED` to `true` after this one-time setup:

1. Create the Vercel project with *Root Directory* `frontend`. Add `NEXT_PUBLIC_API_BASE_URL` (the backend's `https://` address) and `NEXT_PUBLIC_USE_MOCKS` in its environment variables. They are baked into the build.
2. *Disconnect* the GitHub repository in the project's Git settings. Otherwise Vercel deploys by itself as well and every push is deployed twice.
3. Add the secrets `VERCEL_TOKEN`, `VERCEL_ORG_ID`, `VERCEL_PROJECT_ID` (the last two are in `.vercel/project.json` after `vercel link`) and the variable `FRONTEND_URL`.

---

## Start and stop

The service is kept at 0 tasks, so nothing runs or bills. A deploy then only registers the new version. To use the live backend, run `backend/scripts/backend-power.sh start` (needs the GitHub CLI `gh`, signed in), and `backend/scripts/backend-power.sh stop` when done. It runs the *Start or stop the backend* workflow and waits for it; the same workflow can be run by hand from the Actions tab (*Run workflow*). A running task costs about $0.05 an hour (an estimate as of December 2026; check AWS pricing).

---

## Not covered yet

- **Database migrations.** The tables are created at startup with `create_all`, which never changes a table that already exists. A change to an existing column needs a migration tool (such as Alembic) before it can be deployed.
- **The live check and the rollback have not run against a real task.** `ci.yml` runs on every pull request and passes on `main`, and `deploy.yml` has built, smoke-tested and published the image to ECR and registered it on the real ECS service. Because the service sits at 0 tasks, the "check the live service" and "roll back" steps were skipped in those runs; their shell logic was run locally against a fake AWS CLI and a fake backend, and both workflow files pass `actionlint`. The pipeline's Vercel job has never run (the dashboard deploys through Vercel's own integration).
- **No vulnerability scan blocks a merge.** `npm audit --omit=dev` reported 0 issues as of `next@16.5.1`; run it again now and then, because new advisories appear over time. The `shadcn` CLI, which pulled in about 20 more, is a dev dependency because it only supplies one stylesheet at build time.

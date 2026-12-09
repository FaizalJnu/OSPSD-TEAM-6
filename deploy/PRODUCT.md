# Deploying the meeting prep product (HW3)

Owner: Debasmith. Runs on nyc (OCI Ashburn, ARM64) behind its Traefik. Tear down
after the course ends; see [Teardown](#teardown).

| Branch | URL | Portainer stack | GitHub environment |
|---|---|---|---|
| `dev` | https://dsm-staging.packapunch.xyz | `meeting-prep-staging` | `product-dev` |
| `main` | https://dsm.packapunch.xyz | `meeting-prep-prod` | `product-main` |

## How a deploy works

```text
push to dev or main
  -> .github/workflows/deploy-product.yml
       test:   pytest in product/ and interface/ (fakes, no credentials)
       build:  product/Dockerfile and interface/Dockerfile -> ghcr.io/.../{product,web}:sha-<commit>
       deploy: Portainer applies this revision's stack file, IMAGE_TAG=sha-<commit> and RELEASE=<commit>
               migrate runs `python -m meeting_prep.db upgrade`, then api, m1, agent and web start
       wait:   GET /health until it reports the new commit
       smoke:  product/scripts/smoke_check.py (Milestone 1 journey, effects read back, cleanup)
```

Pull requests only test, build and validate the stack file. They never receive
deployment credentials.

The update uses `deploy/product-stack.yml` from the checked-out revision, not the
old copy in Portainer. `product/scripts/product_stack_update.py` keeps the stack's existing
environment variables and replaces only `IMAGE_TAG` and `RELEASE`. Routing and
service environment wiring therefore ship with the images. Local changes to the
Portainer file must also be made in the repository to survive the next deploy.

The signed-in Usage page calls `/v1/usage`, which must route to `api`, rather than
fall through to `web`. After deployment, sign in and check `/usage` and its live
counter. This checks the deployed gateway as well as the application.

## What runs

| Service | Image and command | Reached at |
|---|---|---|
| `migrate` | product, `python -m meeting_prep.db upgrade`, then exits | nothing |
| `api` | product, the signed-in user API | `/v1/auth`, `/v1/connections`, `/v1/documents`, `/v1/calendar`, `/v1/issues`, `/v1/proposals/{id}/execute` |
| `m1` | product, the Milestone 1 API | `/health`, `/health/providers`, `/v1/review-meetings` |
| `agent` | product, the agent service | internal only: `http://dsm-<env>-agent:8001` |
| `web` | web (built from `interface/`) | every other path |

The interface and the agent call the API through `https://<PUBLIC_HOST>`: the
agent requires HTTPS, and the interface sends its sign-in, connections, documents
and usage requests to one base URL. An `extra_hosts` entry maps `PUBLIC_HOST` to the Docker host, so those
calls reach Traefik's published port 443 without leaving nyc, and the Traefik stack
needs no changes.

## One-time setup

Done once by hand. Everything after this is automatic.

1. **DNS (Cloudflare):** A records `dsm` and `dsm-staging` -> nyc's public IP.
2. **Neon:** one branch per environment; copy each connection string.
3. **Calendar token folder** for the Milestone 1 test account, on nyc:
   ```bash
   sudo mkdir -p /opt/meeting-prep/staging /opt/meeting-prep/prod
   # copy the authorized token file into each as calendar-token.json
   sudo chown -R 10001:10001 /opt/meeting-prep
   sudo chmod 600 /opt/meeting-prep/*/calendar-token.json
   ```
   The token lasts 7 days while the Google app is in Testing
   mode: re-run `python -m team5_calendar.authorize`, replace both copies and
   `CALENDAR_TOKEN_JSON`, then update the stacks.
4. **Images:** after the first push builds them, either set the `product` and `web`
   packages on GitHub to public (package owner only), or add `ghcr.io` as a registry
   in Portainer with a personal access token that has only `read:packages`, and give
   the nyc environment access to it.
5. **Portainer stacks** on environment `nyc`: paste `deploy/product-stack.yml` into
   Editor for each stack and set its variables (below).
6. **GitHub:** repository secret `PORTAINER_NYC_ENDPOINT_ID`, and the environment
   secrets below in `product-dev` and `product-main`. Then re-run the failed deploy.

### Portainer stack variables

| Variable | Same in both stacks? | What it is |
|---|---|---|
| `ENV_NAME` | no: `staging` / `prod` | Names containers and Traefik routers |
| `PUBLIC_HOST` | no | `dsm-staging.packapunch.xyz` / `dsm.packapunch.xyz` |
| `DATABASE_URL` | no | That environment's Neon branch |
| `CONNECTION_TOKEN_KEY` | no | Encrypts provider tokens. One per environment. To rotate, put the new key first and the old one after a comma; dropping the old key forces every user to reconnect |
| `PRODUCT_API_KEY` | no | Key for the Milestone 1 API (m1) and the smoke check. The web container does not get it: the interface acts only with the signed-in person's session |
| `GOOGLE_SIGNIN_CLIENT_ID`, `GOOGLE_SIGNIN_CLIENT_SECRET` | yes | Google Web OAuth client (Darsh) |
| `TRELLO_APP_KEY`, `TRELLO_APP_SECRET` | yes | Our Trello app (Vikram). The user API won't start without the secret |
| `GROQ_API_KEY` | yes | The agent's model |
| `AGENT_TOKENS_PER_MINUTE`, `AGENT_TOKENS_PER_DAY` | per environment | Shared agent admission budget. Defaults: 7000/minute and 180000/day; each run reserves 6000. Both must fit a run. |
| `AGENT_PROVIDER_TOKENS_PER_MINUTE` | matches the model account | Actual provider quota used for remaining-token headroom. Default 8000; the local minute budget must not exceed it. Confirm the quota before raising the settings. |
| `JOB_GRANT_KEY` | no | Signs background jobs' read-only grants; at least 32 characters, the same on the agent and the API. One per environment. Without it, background jobs stay queued and expire |
| `USER_STORAGE_PROVIDER` | yes | `team6-s3` once the product bucket exists, else empty |
| `S3_ENDPOINT`, `S3_REGION`, `S3_BUCKET`, `S3_ACCESS_KEY`, `S3_SECRET_KEY` | yes | The product bucket |
| `STORAGE_PROVIDER`, `TRACKER_PROVIDER`, `CALENDAR_PROVIDER` | yes | Milestone 1: `team6-s3`, `team4-trello`, `team5-google` (default `fake`) |
| `TRELLO_API_KEY`, `TRELLO_TOKEN`, `TRELLO_LIST_ID` | yes | Milestone 1 Trello test account |

`IMAGE_TAG` and `RELEASE` are set by the workflow.

### GitHub secrets

The deploy job reads GitHub secrets, never the Portainer stack's.

| Where | Secrets |
|---|---|
| Repository secrets (shared) | `PORTAINER_URL`, `PORTAINER_TOKEN`, `PORTAINER_NYC_ENDPOINT_ID`, and the smoke check's provider settings, matching the stacks: `STORAGE_PROVIDER`, `TRACKER_PROVIDER`, `CALENDAR_PROVIDER`, `S3_*`, `TRELLO_API_KEY`, `TRELLO_TOKEN`, `TRELLO_LIST_ID`, `CALENDAR_TOKEN_JSON` (the token file's contents) |
| Environment `product-dev` | `PORTAINER_STACK_ID` (the staging stack), `PRODUCT_API_KEY` (staging's) |
| Environment `product-main` | `PORTAINER_STACK_ID` (the prod stack), `PRODUCT_API_KEY` (prod's) |

An environment secret overrides a repository secret with the same name. Keep
`PORTAINER_STACK_ID` and `PRODUCT_API_KEY` out of the repository level, so a deploy
whose environment is missing them fails instead of updating the wrong stack.
Creating environments needs the repository owner.

To redeploy a branch without a new commit: Actions → **Deploy product** → **Run
workflow** → pick `dev` or `main`.

## Which commit is running?

`curl https://dsm-staging.packapunch.xyz/health` reports `commit`. In Portainer,
the stack's `RELEASE` variable holds the same value.

## Roll back

Open the last good **Deploy product** run for that branch and re-run its `deploy`
job. It points the stack back at that run's images and runs the smoke check again.
Or, in Portainer, set `IMAGE_TAG` to an older `sha-<commit>` and `RELEASE` to that
commit, then update the stack.

A rollback restores code and configuration. It does not undo database migrations
or anything a faulty release wrote to providers.

The smoke check fails while the kill switch is on (writes return 503), so turn it
off before re-running a deploy.

## Sandbox stack (game day and load tests)

A third copy of the product for anything that breaks things on purpose or sends a lot
of traffic: the game day, load tests, trying a risky change. Staging stays usable for
the team, and every provider is fake, so nothing reaches a real bucket, board or
calendar. Only the agent's model (Groq) is real, and it shares the team's token budget.

Create it when you need it and delete it when you're done. The deploy workflow never
touches it; you set the image by hand.

1. **DNS (Cloudflare):** A record `dsm-sandbox` -> nyc's public IP.
2. **Neon:** create branch `sandbox` from `staging`; copy its pooled connection string.
3. **On nyc:** `sudo mkdir -p /opt/meeting-prep/sandbox && sudo chown 10001:10001 /opt/meeting-prep/sandbox`
   (m1 mounts this folder; it stays empty, because fake providers need no calendar token).
4. **Portainer:** Stacks > Add stack > `meeting-prep-sandbox`, paste `deploy/product-stack.yml`,
   and set only these variables. Leave every other one out, so the stack can't reach a
   real provider:

   | Variable | Value |
   |---|---|
   | `ENV_NAME` | `sandbox` |
   | `PUBLIC_HOST` | `dsm-sandbox.packapunch.xyz` |
   | `IMAGE_TAG`, `RELEASE` | `sha-<commit>` and `<commit>`, usually what staging runs (its `/health`) |
   | `DATABASE_URL` | the `sandbox` branch |
   | `USER_PROVIDERS` | `fake` |
   | `CONNECTION_TOKEN_KEY` | a fresh key, never staging's or production's |
   | `PRODUCT_API_KEY` | a fresh key |
   | `GOOGLE_SIGNIN_CLIENT_ID`, `GOOGLE_SIGNIN_CLIENT_SECRET` | same as staging (the user API won't start without them) |
   | `GROQ_API_KEY` | same as staging |

   `STORAGE_PROVIDER`, `TRACKER_PROVIDER` and `CALENDAR_PROVIDER` default to `fake`. Set
   one to `fake-failing` to make that provider fail on purpose.
5. **Check:** `curl -sS https://dsm-sandbox.packapunch.xyz/health` shows the commit.

Google sign-in on the sandbox needs its redirect URIs added to the OAuth client (ask
Darsh). Without them, use the routes that need no sign-in: `/health`,
`/health/providers` and `/v1/review-meetings` with `PRODUCT_API_KEY`.

**Load tests** go here, not to staging:

```bash
PRODUCT_API_KEY=<sandbox key> uv run python scripts/load_test.py burst \
    --base-url https://dsm-sandbox.packapunch.xyz
```

Don't run `scripts/smoke_check.py` against the sandbox. It reads the effects back
through its own copy of the providers, and fake providers live in memory inside each
container, so it can't see them and would fail.

**Delete it afterwards:** the Portainer stack, the `sandbox` Neon branch, the
`dsm-sandbox` DNS record and `/opt/meeting-prep/sandbox`.

## Clean up a run that used real providers

A Milestone 1 run on staging or production creates a real Trello card, calendar event,
agenda file and run record. The smoke check removes its own. For anything else left
behind (a load test, an evaluation, a smoke check that died halfway), take the run ID
from the response, or from the `[<run_id>]` marker on the card or event, and run
**Actions > Clean up runs > Run workflow**: paste the run IDs (space-separated) and pick
the environment. It uses the same secrets as the smoke check, so no provider credential
leaves GitHub. The log says `all removed` for each run, or what is left. Running it
again retries only what is left. An item with no recorded ID has to be found by its
marker and deleted by hand.

The same script runs locally if you have the provider settings in `product/.env`
(`*_PROVIDER`, `S3_*`, `TRELLO_*`, `CALENDAR_TOKEN_FILE`):

```bash
cd product
uv run --env-file .env python scripts/cleanup_run.py <run_id> [<run_id> ...]
```

## Teardown

Delete both Portainer stacks, the `dsm` and `dsm-staging` DNS records, the Neon
branches, the GHCR packages (`product`, `web`), and `/opt/meeting-prep` on nyc.

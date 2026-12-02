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
       deploy: Portainer API sets IMAGE_TAG=sha-<commit> and RELEASE=<commit> on the stack
               migrate runs `python -m meeting_prep.db upgrade`, then api, m1, agent and web start
       wait:   GET /health until it reports the new commit
       smoke:  product/scripts/smoke_check.py (Milestone 1 journey, effects read back, cleanup)
```

Pull requests only test, build and validate the stack file. They never receive
deployment credentials.

## What runs

| Service | Image and command | Reached at |
|---|---|---|
| `migrate` | product, `python -m meeting_prep.db upgrade`, then exits | nothing |
| `api` | product, the signed-in user API | `/v1/auth`, `/v1/connections`, `/v1/documents`, `/v1/calendar`, `/v1/issues`, `/v1/proposals/{id}/execute` |
| `m1` | product, the Milestone 1 API | `/health`, `/health/providers`, `/v1/review-meetings` |
| `agent` | product, the agent service | internal only: `http://dsm-<env>-agent:8001` |
| `web` | web (built from `interface/`) | every other path |

The interface and the agent call the API through `https://<PUBLIC_HOST>`: the
agent requires HTTPS, and the interface sends sign-in and Milestone 1 requests to
one base URL. An `extra_hosts` entry maps `PUBLIC_HOST` to the Docker host, so those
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
   ```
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
| `CONNECTION_TOKEN_KEY` | no | Encrypts provider tokens. Make once per environment; changing it forces every user to reconnect |
| `PRODUCT_API_KEY` | no | Key for the Milestone 1 API, shared by m1, web and the smoke check |
| `GOOGLE_SIGNIN_CLIENT_ID`, `GOOGLE_SIGNIN_CLIENT_SECRET` | yes | Google Web OAuth client (Darsh) |
| `TRELLO_APP_KEY`, `TRELLO_APP_SECRET` | yes | Our Trello app (Vikram). The user API won't start without the secret |
| `GROQ_API_KEY` | yes | The agent's model |
| `USER_STORAGE_PROVIDER` | yes | `team6-s3` once the product bucket exists, else empty |
| `S3_ENDPOINT`, `S3_REGION`, `S3_BUCKET`, `S3_ACCESS_KEY`, `S3_SECRET_KEY` | yes | The product bucket |
| `STORAGE_PROVIDER`, `TRACKER_PROVIDER`, `CALENDAR_PROVIDER` | yes | Milestone 1: `team6-s3`, `team4-trello`, `team5-google` (default `fake`) |
| `TRELLO_API_KEY`, `TRELLO_TOKEN`, `TRELLO_LIST_ID` | yes | Milestone 1 Trello test account |

`IMAGE_TAG` and `RELEASE` are set by the workflow.

### GitHub environment secrets (`product-dev`, `product-main`)

`PORTAINER_STACK_ID`, `PRODUCT_API_KEY` (same value as the stack's), and the
smoke check's provider settings, matching the stack: `STORAGE_PROVIDER`,
`TRACKER_PROVIDER`, `CALENDAR_PROVIDER`, `S3_*`, `TRELLO_API_KEY`, `TRELLO_TOKEN`,
`TRELLO_LIST_ID`, and `CALENDAR_TOKEN_JSON` (the token file's contents).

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

## Teardown

Delete both Portainer stacks, the `dsm` and `dsm-staging` DNS records, the Neon
branches, the GHCR packages (`product`, `web`), and `/opt/meeting-prep` on nyc.

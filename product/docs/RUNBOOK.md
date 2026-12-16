# Runbook

What to do when something breaks in the deployed product, and how to do the routine operations (deploy, rollback, kill switch, restore, token renewal). Written so someone who did not build the deployment can follow it.

On call during launch week: Debasmith (deploys, infra). Escalate to the owner of the broken part: Darsh (sign-in, connections), Vikram (agent, kill switch, Trello), Prateek (interface), Faizal (storage service).

On-call backup: Vikram. Reach the team in Slack. If the site is down, check `curl https://dsm.packapunch.xyz/health` from a phone.

## Quick facts

| | Staging | Production | Sandbox |
|---|---|---|---|
| URL | https://dsm-staging.packapunch.xyz | https://dsm.packapunch.xyz | https://dsm-sandbox.packapunch.xyz |
| Git branch | `dev` | `main` | none: the image is set by hand |
| Portainer stack | `meeting-prep-staging` | `meeting-prep-prod` | `meeting-prep-sandbox` |
| GitHub environment | `product-dev` | `product-main` | none: the deploy workflow never touches it |
| Neon branch | `staging` | `production` | `sandbox` |
| Containers | `dsm-staging-*` | `dsm-prod-*` | `dsm-sandbox-*` |

The sandbox is set up by hand, for game days and load tests, and uses fake providers only. See [Sandbox stack](../../deploy/PRODUCT.md#sandbox-stack-game-day-and-load-tests).

Each stack runs five containers:

| Container | What it does |
|---|---|
| `dsm-<env>-migrate` | Runs database migrations, then exits. The API waits for it to finish. |
| `dsm-<env>-api` | User API: sign-in, connections, documents, calendar, issues, approvals. |
| `dsm-<env>-m1` | Milestone 1 API: `/health`, `/health/providers`, `/v1/review-meetings`. |
| `dsm-<env>-agent` | The agent. Not exposed publicly; the web container talks to it directly. |
| `dsm-<env>-web` | The interface users see. |

More detail on the setup: [deploy/PRODUCT.md](../../deploy/PRODUCT.md).

## First checks

Run these before anything else. They tell you which part is broken.

```sh
curl -sS https://dsm.packapunch.xyz/health
read -rsp "PRODUCT_API_KEY: " KEY; echo
curl -sS -H "Authorization: Bearer $KEY" https://dsm.packapunch.xyz/health/providers
unset KEY
```

- `/health` shows the running commit in `commit`. Compare it with the latest commit on the branch. It needs no key.
- `/health` is served by the `m1` container, so it can be ok while the `api`, `web` or `agent` container is down.
- `/health/providers` shows whether storage, tracker and calendar respond. It needs the environment's `PRODUCT_API_KEY` (from the stack variables) and returns 401 `unauthorized` without it.

Then in Portainer, open the stack and check that every container is running and healthy (`migrate` should show exited with code 0). Do this every time, even when `/health` is ok.

| Symptom | Likely cause | Go to |
|---|---|---|
| 404 on every path | Stack is down, or Traefik has no router for the host | [Stack down](#stack-down) |
| 502 or 504 | A container is stopped, restarting or unhealthy | [Container crashing](#container-crashing) |
| `/health` ok, but a container is restarting or unhealthy | That container is failing; `/health` comes from `m1`, so it does not show this | [Container crashing](#container-crashing) |
| `/health` fine, `/health/providers` shows calendar failing with `invalid_grant` | The Milestone 1 calendar token expired (every 7 days) | [Renew the calendar token](#renew-the-calendar-token) |
| Sign-in fails with `redirect_uri_mismatch` | Google OAuth client is missing this origin | Ask Darsh to add the redirect URI |
| Sign-in says access blocked | The user is not on the Google test-user list | Ask Darsh to add them |
| Wrong commit on `/health` after a merge | Deploy failed or is still running | [Deploy failed](#deploy-failed) |
| Agent doing something harmful or a provider misbehaving | Needs writes stopped now | [Kill switch](#kill-switch) |
| Data missing or corrupted | Bad migration or bad write | [Restore the database](#restore-the-database) |

## Logs

Portainer > Containers > pick the container > Logs. Turn on timestamps and set the line count to a few hundred.

Access logs are off on purpose (in uvicorn and in Traefik for these routes), so request URLs with tokens never land in logs. You see application logs and errors only.

## Deploy

Deploys are automatic. Nobody runs them by hand.

1. Merge a pull request into `dev`. The **Deploy product** workflow builds both images, updates `meeting-prep-staging`, waits until `/health` shows the new commit, then runs `product/scripts/smoke_check.py`.
2. For production, the release manager merges `dev` into `main`. Same steps against `meeting-prep-prod`.
3. A deploy counts as done only when the smoke step is green.

To re-run a deploy without a new commit: GitHub > Actions > Deploy product > Run workflow > pick the branch.

### Deploy failed

Open the failed run in GitHub Actions and check which step failed.

| Step | What it means | Fix |
|---|---|---|
| test | A unit test failed | Fix the code; nothing was deployed. |
| build | Image build or push failed | Re-run once (GHCR has transient errors). If it fails again, read the log. |
| Update stack | Portainer rejected the call | Check the `PORTAINER_*` secrets and that the stack ID is right for this environment. |
| Wait for health | New containers never served the new commit | Check container logs in Portainer. Usually a missing stack variable or a failed migration. |
| Smoke check | The app runs but a real request fails | Read the smoke output. If the kill switch is on, the smoke check fails on purpose. |

If production is broken after a deploy, roll back first and debug after.

## Rollback

Goes back to the previous image. Takes about two minutes.

1. Find the last good commit: GitHub > Actions > Deploy product, filter by branch, open the last green run before the bad one, copy the full commit SHA. For the sandbox, which GitHub Actions does not deploy, see [Find the previous release for the sandbox](#find-the-previous-release-for-the-sandbox).
2. Portainer > Stacks > the stack > Editor. In the environment variables set:
   - `IMAGE_TAG` = `sha-<full sha>`
   - `RELEASE` = `<full sha>`
3. Click **Update the stack** with **Re-pull image** turned on.
4. Check `curl -sS https://<host>/health` shows the old commit, and `/health/providers` is healthy.
5. Staging and production only: revert the bad commit in git (pull request with `git revert`). Otherwise the next merge redeploys it. This step does not apply to the sandbox.

Rolling back the image does not roll back the database, so roll back only to a release that already knows the current schema. An older release's `migrate` container exits 1 on a revision it doesn't know, and the API never starts: in the December 9 game day, v0.3.0 could not start on a database at revision 0007 ([findings](GAME_DAY.md#findings)). Before step 2, check that the target commit has every file in `product/src/meeting_prep/db/migrations/versions/` that the current release has. If it doesn't, roll forward with a fix instead. If a migration damaged data, also follow [Restore the database](#restore-the-database).

### Find the previous release for the sandbox

GitHub Actions does not deploy the sandbox, so it has no Deploy product runs of its own.

- The current release is the commit `/health` shows. The stack's `IMAGE_TAG` is `sha-<that commit>`.
- The previous release is the last green Deploy product run on `dev` before that commit. Copy its full commit SHA.
- Every `dev` deploy pushed an image tagged `sha-<full sha>`, so that tag exists. Continue with step 2 above.

### Stack down

1. Portainer > Stacks. If the stack is stopped, start it.
2. If it is running but the site returns 404, check the `api`, `m1` and `web` containers are on the `proxy` network and have their Traefik labels (compare with `deploy/product-stack.yml`).
3. Check Traefik itself is up (other sites on the same server will also be down if it isn't).

### Container crashing

1. Portainer > Containers > the container > Logs. The last lines usually name the problem.
2. `... is not set`: a stack variable is missing. Add it under the stack's environment variables and update the stack (no re-pull needed).

   If the variable is already in the stack's environment variables, the stack file is not passing it on. Open Portainer > Stacks > the stack > Editor and compare the environment keys with `deploy/product-stack.yml`. A misspelled key means the container never gets the variable. Fix the key and click **Update the stack** (no re-pull needed).
3. Database connection errors: check Neon is up and that `DATABASE_URL` points at the right branch.
4. `migrate` exited non-zero: the API will not start. Read the migrate logs. Roll back if the migration came with the latest deploy.

## Kill switch

Stops new agent messages, proposal approvals and executions, and `POST /v1/review-meetings` (they return 503 `writes_paused`). Reads, run and proposal status, rejecting a proposal, sign-in and sign-out keep working, and the interface shows that new runs are paused. The setting lives in the database, so it takes effect on the next request in every container, with no restart.

Turn it on:

1. Portainer > Containers > `dsm-<env>-api` (or `dsm-<env>-m1`, both work) > Console > Command `/bin/sh` > Connect.
2. Run:
   ```sh
   python -m meeting_prep.kill_switch on --reason "Trello is creating duplicate cards" --by yourname
   python -m meeting_prep.kill_switch status
   ```
   `status` should print `writes: PAUSED since ...`. Exit code 2 means `DATABASE_URL` is missing or the database is unreachable.
3. Check the interface shows the paused message, and post in the team chat that the switch is on and why.

Turn it off once the cause is fixed:

```sh
python -m meeting_prep.kill_switch off --reason "Fixed in 1a2b3c4" --by yourname
python -m meeting_prep.kill_switch status
```

If Portainer's console doesn't connect, SSH to the server and run the same command with `docker exec -it dsm-<env>-api python -m meeting_prep.kill_switch status`.

While the switch is on, the smoke check fails, so any deploy in that window goes red. That is expected. Turn the switch off before re-running the deploy.

## Stop a container on purpose

A stopped container does not stay stopped. Updating a Portainer stack starts every container in it, including the ones someone stopped by hand, and the deploy workflows update stacks on every merge. On December 7 the storage service was stopped at 07:40 to close an exposure, and the next **Deploy storage service** run started it again at 11:24 ([postmortem](POSTMORTEM.md#timeline)).

So when you stop a container on purpose, also stop whatever deploys it, in the same sitting:

| Containers | Deployed by | How to stop it |
|---|---|---|
| `dsm-staging-*`, `dsm-prod-*` | **Deploy product** workflow, on every merge to `dev` or `main` | `gh workflow disable "Deploy product"` (stops deploys to both environments) |
| `ds`, `ds-dev` (storage service, on amster) | **Deploy storage service** workflow | `gh workflow disable "Deploy storage service"`. Off since December 8. |
| `dsm-sandbox-*`, `dsm-monitor-*` | Nothing automatic; only a person updating the stack in Portainer | Tell the team in chat not to update the stack |

1. Stop the container (Portainer > Containers > Stop), or the whole stack.
2. Disable its workflow, then check: `gh workflow list --all` shows it as `disabled_manually`.
3. Post in the team chat what you stopped, what you disabled, why, and what must be true before it comes back.

If the goal is only to stop the agent writing, use the [kill switch](#kill-switch) instead: it stops writes without stopping containers, and deploys do not undo it.

Turn it back on, in this order, once the cause is fixed:

1. Start the container or stack in Portainer, then check `/health` and `/health/providers` ([first checks](#first-checks)).
2. `gh workflow enable "<workflow name>"`, then check `gh workflow list --all` shows it `active`.
3. Post in the team chat that it is back.

The storage service is a special case: before turning its workflow back on, point it at its own empty bucket, so it can never serve product files again ([postmortem follow-ups](POSTMORTEM.md#follow-ups)).

## Restore the database

The database is Neon Postgres. Neon keeps a history of changes, so you can create a branch of the database as it was at an earlier time. Check the project's restore window under Settings in the Neon console; you can only go back that far.

Always restore into a new branch first and check it before touching the live one.

1. Pick a time just before the damage (UTC).
2. Neon console > Branches > Create branch. Parent: `production` (or `staging`). Choose **past point in time** and enter that time. Name it `restore-<date>`.
3. Copy the new branch's connection string (pooled).
4. Check it:
   ```sh
   psql "<connection string>" -c '\dt'
   psql "<connection string>" -c 'select count(*) from <table>;'
   ```
   Compare row counts with what you expect and with the live branch.
5. If it looks right, point the stack at it: Portainer > the stack > set `DATABASE_URL` to the new connection string > Update the stack. The migrate container runs first and brings the schema up to date.
6. Check `/health`, `/health/providers`, and sign in on the site.
7. Write down the time chosen, the branch name and the row counts in the incident notes. Keep the old branch until the team agrees it can go.

## Renew the calendar token

The Milestone 1 API uses a Google Calendar token for the test account. Google's testing mode expires it every 7 days. Next renewal is due before Dec 9, 2026.

1. On your laptop, with the Desktop OAuth client file:
   ```sh
   uv run python -m team5_calendar.authorize --client-secrets client_secret.json --token-file calendar-token.json
   ```
   Sign in as the calendar test account.
2. Copy `calendar-token.json` to the server at `/opt/meeting-prep/<env>/calendar-token.json` for each environment, then:
   ```sh
   sudo chown 10001:10001 /opt/meeting-prep/<env>/calendar-token.json
   sudo chmod 600 /opt/meeting-prep/<env>/calendar-token.json
   ```
3. Restart the `dsm-<env>-m1` container in Portainer.
4. Update the GitHub secret the smoke check uses:
   ```sh
   gh secret set CALENDAR_TOKEN_JSON < calendar-token.json
   ```
5. Check `/health/providers` shows calendar healthy, then delete the local copy.

User connections (each user's own calendar) are separate. The Google app is published, so they no longer expire after 7 days. A connection made while the app was in testing mode may still expire; the user reconnects from the interface.

## Rotate a secret

- **`CONNECTION_TOKEN_KEY`** (encrypts users' stored provider tokens): generate a new key and set the variable to `new_key,old_key`, so old tokens still decrypt. Update the stack. Remove the old key only after every stored token has been re-encrypted.
- **`PRODUCT_API_KEY`**: generate with `openssl rand -hex 32`, set it in the stack and in the matching GitHub environment (`product-dev` or `product-main`), update the stack, and send it privately to whoever needs it.
- **Trello or Google client secrets**: get new values from the owner (Vikram or Darsh), update the stack variables and the GitHub secrets.

Never paste secrets in the team chat or commit them. Send them by direct message.

## Handle a deletion request

Users cannot delete their agendas or conversations in the app yet, so a request to delete an account is handled by hand. [PRIVACY.md](PRIVACY.md#removing-your-data) tells users to email fr2471@nyu.edu or message Darsh or Faizal in Slack.

**Who:** Faizal or Darsh answers the user. Debasmith does the deletion, since it needs the Neon console and the product bucket. Keep the user's email out of GitHub issues and the group chat; use direct messages.

1. **Check who is asking.** The request must come from the email address the user signs in with. If it doesn't, ask them to write from that address.
2. **Ask the user to disconnect first.** On the Connections page, disconnecting Google Calendar and Trello revokes our access at the provider. We cannot revoke it ourselves once the rows are deleted. If they can't sign in, tell them to remove Meeting Prep from their Google Account (Security, Third-party connections) and their Trello account settings.
3. **Find the user's ID.** Neon console > `production` branch > connection string (pooled). Then:
   ```sh
   read -rsp "DATABASE_URL (production): " DB; echo
   psql "$DB" -v email='user@example.com' <<'SQL'
   select id, created_at from users where email = :'email';
   SQL
   ```
   Expect one row. If there is none, check the `staging` branch too (only the team used staging). If there are two, stop and ask Darsh.
4. **Delete their files from the bucket.** Every file the product writes for a user is under `users/<user_id>/` (agendas under `reviews/`, run records under `review-runs/`). The bucket is the stack's `S3_BUCKET` variable. With the OCI CLI:
   ```sh
   USER_ID=<id from step 3>
   oci os object list --bucket-name <bucket> --prefix "users/$USER_ID/" --all --query 'data[].name'
   oci os object bulk-delete --bucket-name <bucket> --prefix "users/$USER_ID/" --force
   oci os object list --bucket-name <bucket> --prefix "users/$USER_ID/" --all --query 'data[].name'
   ```
   The last list must be empty. Without the CLI: OCI console > Object Storage > Buckets > the bucket > Objects, search for the prefix, select all, Delete.
5. **Delete their rows from the database.** One transaction, children before parents, since the foreign keys do not cascade:
   ```sh
   psql "$DB" -v uid="$USER_ID" <<'SQL'
   \set ON_ERROR_STOP on
   begin;
   delete from outcomes where user_id = :'uid';
   delete from approvals where user_id = :'uid';
   delete from agent_jobs where user_id = :'uid';
   delete from proposals where user_id = :'uid';
   delete from agent_runs where user_id = :'uid';
   delete from messages where user_id = :'uid';
   delete from conversations where user_id = :'uid';
   delete from connection_challenges where user_id = :'uid';
   delete from provider_connections where user_id = :'uid';
   delete from sessions where user_id = :'uid';
   delete from users where id = :'uid';
   commit;
   SQL
   unset DB
   ```
   Each line prints `DELETE <n>`; keep the counts. If any line fails, the whole transaction is rolled back and nothing is deleted.
6. **Confirm it is gone.** Run step 3's query again (no rows) and step 4's last list (empty). Signing in again with that Google account creates a new, empty account.
7. **Reply to the user**, by email or direct message: what was removed (account, conversations, agendas and run records, stored connections) and the date. Also tell them what stays:
   - Calendar events and Trello cards they approved are in their own Google and Trello accounts; they delete those there.
   - Neon keeps a history of the database for its restore window (see [Restore the database](#restore-the-database)), so deleted rows stay restorable until the window passes or the branch is deleted at [teardown](#teardown).
   - Container logs hold no tokens or file contents, and are gone when the containers are removed.
8. **Record it** in a direct message to Darsh: the date, who did it, and the counts from step 5. No email address.

## Monitoring

Dashboard (read-only, no login): https://dsm-status.packapunch.xyz

| What | How |
|---|---|
| Checks | blackbox_exporter fetches prod and staging `/health` every 30 s, and prod `/health/providers` (with prod's `PRODUCT_API_KEY`) every 60 s |
| Storage | Prometheus, kept 30 days |
| Dashboard and alerts | Grafana. Alerts go to Debasmith on Discord with the runbook link, and again when they clear |
| Where it runs | Portainer stack `dsm-monitoring` on amster (the storage service's server), not nyc, so it still alerts if nyc goes down |
| Config | `deploy/monitoring-stack.yml` and `deploy/monitoring/`, copied to `/opt/monitoring/` on amster. The prod key is only in `/opt/monitoring/blackbox/prod-api-key` (owner `nobody`, mode 400). The Discord webhook URL and the Grafana admin password are stack variables. |

Alert rules:

- **Production /health failing:** prod `/health` fails for 2 minutes. See [Health check failing](#health-check-failing).
- **Production provider check failing:** prod `/health/providers` fails for 5 minutes. See [Provider check failing](#provider-check-failing).

### Status page

https://faizaljnu.github.io/OSPSD-TEAM-6/ is the public page for users. It shows our availability
target, the current value and the launch-week incidents.

- **Target:** at least 99% of checks on production `/health` succeed over the last 30 days.
  Planned work counts as downtime. Faizal set it on December 16, after launch week.
- **Where the value comes from:** the checks above, read through the dashboard's public
  read-only access. Time when the monitor itself was off counts as neither up nor down.
- **When it updates:** about every 30 minutes, by the **Status page** workflow on `main`. A
  merge into `dev` or `main` that changes the page also publishes it.
- **Add an incident:** add a row to the table in `product/scripts/status_page.html` and merge it.
- **The page says there is no current figure:** the workflow could not read the monitor. Open
  the dashboard. If it is down too, check the `dsm-monitoring` stack on amster.

### Update the monitoring config

1. Change the files in `deploy/monitoring/`, copy them to amster (`scp -r deploy/monitoring amster:/tmp/monitoring`), then `sudo cp -r /tmp/monitoring/. /opt/monitoring/`.
2. Folders must be 755 and files 644, except `prod-api-key`, which stays 400. Grafana runs as uid 472 and gets `permission denied` otherwise.
3. Restart the container whose config changed (`dsm-monitor-grafana` or `dsm-monitor-prometheus`). Blackbox reads a new key on its next probe.

### Alert test (Dec 9, 2026, America/New_York)

| Time | Event |
|---|---|
| 5:34 pm | Stopped `dsm-prod-m1` on prod. `/health` returned 404. |
| 5:36 pm | Discord: **Firing**, Production /health failing, with the runbook link |
| 5:40 pm | Started `dsm-prod-m1`. `/health` ok again. |
| 5:41 pm | Discord: **Resolved** |

Time to detect: 2 minutes, the rule's wait time. The alert cleared on its own after the fix.

Earlier the same day the provider alert also fired for real: the probe had staging's key and got 401 for 5 minutes. It cleared on its own at 5:32 pm once prod's key was set.

### Known gaps

- No app-level metrics yet: run IDs in every log line, p50/p95/p99 latency, model tokens and queued work need OpenTelemetry in the product code.
- Monitoring runs on one server with no backup. If amster is down, nothing alerts. Fallback: `curl https://dsm.packapunch.xyz/health` from a phone, and the Deploy product smoke check.

## Alerts

### Health check failing

Fires when `https://dsm.packapunch.xyz/health` fails repeatedly. Goes to Debasmith.

1. Run the [first checks](#first-checks).
2. If a deploy just happened, [roll back](#rollback).
3. Otherwise follow the symptom table.
4. Post in the team chat when it fires and when it clears, with the times.

### Provider check failing

Fires when `/health/providers` reports a provider down.

1. Check which provider. Calendar with `invalid_grant` means [renew the calendar token](#renew-the-calendar-token).
2. Trello or storage failing: check the provider's status page, then the stack variables for that provider.
3. If a provider is writing bad data, turn on the [kill switch](#kill-switch).

## Teardown

Scheduled for Dec 16, 2026. Remove both Portainer stacks, the `/opt/meeting-prep/` folders, the GHCR images, the Neon branches, and the GitHub environments. Revoke the Trello token, and move the Google app back to testing or delete its OAuth client.

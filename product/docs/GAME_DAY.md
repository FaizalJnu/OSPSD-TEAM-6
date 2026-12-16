# Game day: recover the sandbox using only the runbook (issue #222)

Debasmith broke the sandbox on purpose. Vikram found and fixed it using only
[RUNBOOK.md](RUNBOOK.md), then rolled the sandbox back to the previous release. This
is the record, and the runbook changes it led to.

## Setup

| | |
|---|---|
| Date | Sunday, December 6, 2026. Times are America/New_York (UTC-5) |
| Injector | Debasmith (his B7 row) |
| Responder | Vikram (V9 row) |
| Environment | `dsm-sandbox.packapunch.xyz`, Portainer stack `meeting-prep-sandbox`, containers `dsm-sandbox-*` |
| Rules | Use only the runbook: no asking the injector, no reading code |

Vikram ran the drill with Claude, an AI assistant working in his browser. Claude did
the Portainer and GitHub clicks under Vikram's direction.

## Scenario

Debasmith sent this at 17:54:

> the sandbox is broken: users say dsm-sandbox doesn't work. fix it using only the
> runbook, nothing else (no asking me, no reading code).

- **Part 1:** find and fix it.
- **Part 2:** treat the current sandbox release as bad and roll it back to the
  previous one, using the Rollback section.
- Keep a timed log.

## Timeline

| Time | What happened | Runbook section |
|---|---|---|
| 19:19:07 | Started. `/health` returned 200 `{"status":"ok"}` with commit `6b8ad8b`. The site `/` returned 200. | [First checks](RUNBOOK.md#first-checks) |
| 19:19:37 | Portainer > Containers: `dsm-sandbox-api` was restarting. `m1` and `web` healthy, `agent` running, `migrate` exited 0. | [First checks](RUNBOOK.md#first-checks), then [Container crashing](RUNBOOK.md#container-crashing) |
| 19:19:50 | `dsm-sandbox-api` logs: `meeting_prep.config.ConfigError: GOOGLE_SIGNIN_CLIENT_ID is not set`. Step 2 says to add the missing stack variable, but `GOOGLE_SIGNIN_CLIENT_ID` was already set in the stack's environment variables. The stack file in Portainer's Editor had the key misspelled as `GOOGLE_SIGNIN_CLIENT_lD` (lowercase L instead of capital I) in the `x-backend-env` block. | [Container crashing](RUNBOOK.md#container-crashing), step 2 |
| 19:22:00 | Fixed the key to `GOOGLE_SIGNIN_CLIENT_ID` in the Editor. **Update the stack** without re-pull. | [Container crashing](RUNBOOK.md#container-crashing), step 2 |
| 19:22:33 | Recovered: `api`, `m1` and `web` healthy, `agent` running, `migrate` exited 0, `/health` ok. | [First checks](RUNBOOK.md#first-checks) |
| 19:22:39 | Rollback started. | [Rollback](RUNBOOK.md#rollback) |
| 19:23:31 | The sandbox was on `6b8ad8bbd66dba2b261f086c462157b4d29ddf8f` (Deploy product run #92 on `dev`). The last green Deploy product run on `dev` before it was #91, `7ee87c5ee55b0962a9201ed73f2bf718399c79a0` ("Add the Jobs page for background agent runs (#214)"). | [Rollback](RUNBOOK.md#rollback), step 1 |
| 19:24:35 | Set `IMAGE_TAG` = `sha-7ee87c5ee55b0962a9201ed73f2bf718399c79a0` and `RELEASE` = `7ee87c5ee55b0962a9201ed73f2bf718399c79a0` in the stack. **Update the stack** with **Re-pull image** on. | [Rollback](RUNBOOK.md#rollback), steps 2 and 3 |
| 19:25:00 | `/health` showed commit `7ee87c5ee55b0962a9201ed73f2bf718399c79a0`. All sandbox containers healthy. | [Rollback](RUNBOOK.md#rollback), step 4 |
| 19:28 | Log sent to Debasmith. | |

## Cause

The stack file in Portainer had the key `GOOGLE_SIGNIN_CLIENT_lD` instead of
`GOOGLE_SIGNIN_CLIENT_ID` in the `x-backend-env` block. The value was set in the
stack's environment variables, but no key passed it on, so the `api` container never
received `GOOGLE_SIGNIN_CLIENT_ID`. The user API does not start without it, so the
container kept restarting.

`/health` stayed ok the whole time, because the `m1` container serves it, not `api`.

## Fix

In Portainer > Stacks > `meeting-prep-sandbox` > Editor, the key was corrected to
`GOOGLE_SIGNIN_CLIENT_ID`, and the stack was updated without re-pulling the image.

## Rollback

The current release was `6b8ad8bbd66dba2b261f086c462157b4d29ddf8f` (Deploy product
run #92 on `dev`). The previous one was the last green Deploy product run on `dev`
before it: #91, `7ee87c5ee55b0962a9201ed73f2bf718399c79a0`. `IMAGE_TAG` and `RELEASE`
were set to that commit and the stack was updated with **Re-pull image** on.

## How recovery was verified

- **Fix:** in Portainer, `api`, `m1` and `web` healthy, `agent` running, `migrate`
  exited 0; `/health` ok.
- **Rollback:** `/health` showed commit `7ee87c5ee55b0962a9201ed73f2bf718399c79a0`,
  and all sandbox containers were healthy.

## Time to recover

| | Start | End | Time |
|---|---|---|---|
| Find and fix | 19:19:07 | 19:22:33 | about 3.5 minutes |
| Rollback | 19:22:39 | 19:25:00 | about 2.5 minutes |

The responder was never blocked for 15 minutes.

## Not part of this drill

- Rollback step 4's `/health/providers` check. It needs the stack's `PRODUCT_API_KEY`.
  A staging drill with that check was declined ([F5](READINESS.md#follow-up-work-and-decisions)).
- Rollback step 5 (`git revert`). It does not apply to the sandbox.

## Runbook gaps and what changed

| Gap found | What this change adds to [RUNBOOK.md](RUNBOOK.md) |
|---|---|
| 1. Quick facts listed only staging and production, not the sandbox. | A Sandbox column in [Quick facts](RUNBOOK.md#quick-facts), from `deploy/product-stack.yml` and `deploy/PRODUCT.md`. |
| 2. `/health` is served by `m1`, so it stayed ok while `api` was down. The symptom table had no row for that. | [First checks](RUNBOOK.md#first-checks) says `/health` can be ok while `api`, `web` or `agent` is down, and that the Portainer container check is required every time. New symptom row: `/health` ok, but a container is restarting or unhealthy, which goes to [Container crashing](RUNBOOK.md#container-crashing). |
| 3. Container crashing step 2 only said to add the variable. It did not cover a variable that is set in the stack but never reaches the container because the stack file key is wrong. | Step 2 of [Container crashing](RUNBOOK.md#container-crashing) now says what to do when the variable is already set: compare the keys in the stack Editor with `deploy/product-stack.yml`, fix a misspelled key, and update the stack without re-pull. |
| 4. Rollback step 1 assumed GitHub Actions deploys the environment. The sandbox is set up by hand, so the previous release had to be found from the `dev` runs. | [Rollback](RUNBOOK.md#rollback) has a section on finding the previous release for an environment that GitHub Actions does not deploy. |
| 5. Rollback step 4's `/health/providers` check needs the `PRODUCT_API_KEY`, so the drill left it out. | No runbook change. [First checks](RUNBOOK.md#first-checks) already says `/health/providers` needs the environment's `PRODUCT_API_KEY`. Listed under follow-ups. |
| 6. Rollback step 5 (`git revert`) does not apply to the sandbox. | Step 5 of [Rollback](RUNBOOK.md#rollback) now says it applies only to staging and production. |

## Follow-ups

- The rollback drill ended on `7ee87c5ee55b0962a9201ed73f2bf718399c79a0`.
  The sandbox was deleted after the December 9 restore drill, as recorded below.
- The drill left out the `/health/providers` check after the rollback. The sandbox is
  deleted, and a staging drill with that check was declined ([F5](READINESS.md#follow-up-work-and-decisions)).

## Database restore drill (Dec 9, 2026)

Run by Debasmith on the sandbox stack (`meeting-prep-sandbox`, commit 7ee87c5) and the Neon branch `sandbox`, a copy of staging. Staging and production were not touched.

Goal: get the database back to a point in time after data loss, and show the app runs on the restored data.

| Time (ET) | Step | Result |
|---|---|---|
| 9:44 | `curl /health` on dsm-sandbox | ok, commit 7ee87c5 |
| 9:45 | Row counts on `sandbox` (restore point T) | see counts below |
| 9:55 | Incident: `DELETE FROM messages;` | messages 68 to 0, other tables unchanged |
| 9:59 | Tried Backup & Restore > Restore from history | Preview at 9:45 showed production's data, so we did not restore (finding 3) |
| 10:03 | Removed the expiry on `sandbox` | Create child branch was greyed out until then (finding 4) |
| 10:05 | Created branch `restore-20261209` from `sandbox` at 9:45 | counts match T |
| about 10:07 | Sandbox stack `DATABASE_URL` set to the restore branch, stack updated | migrate exited 0, containers healthy |
| 10:11 | `curl /health` | ok, app running on restored data |

| Table | Before (9:45) | After incident (9:56) | Restored branch |
|---|---|---|---|
| users | 10 | 10 | 10 |
| conversations | 10 | 10 | 10 |
| messages | 68 | 0 | 68 |
| proposals | 6 | 6 | 6 |
| approvals | 3 | 3 | 3 |
| outcomes | 3 | 3 | 3 |
| agent_runs | 21 | 21 | 21 |

Results:

- Every table matched the 9:45 snapshot after the restore.
- Recovery point: anything written between the restore point and the incident is lost. The drill used 9:45 so the counts could be checked against a known snapshot. In a real incident, pick the last minute before the damage (9:54 here).
- Recovery time: containers were healthy at about 10:07, about 12 minutes after
  the 9:55 delete. The recorded `/health` check at 10:11 was 16 minutes after the
  delete. These observations do not establish a signed-in provider check. Most of
  the delay went to the two Neon traps in findings 3 and 4; the owner's estimate
  for a repeat with those steps known is about 5 minutes, not a second measured drill.
- Neon keeps 6 hours of history on our plan. Older damage can't be undone this way.

### How to restore (runbook)

1. Find the time just before the damage (app logs, or the Neon SQL Editor history).
2. Neon > Branches > the damaged branch > ⋮ > Create child branch. If it is greyed out, remove the branch's expiry first (⋮ > Update expiration).
3. Choose "Branch data and schema from a past point in time" and set the time. The picker uses America/New_York. Set Auto-delete to Never.
4. On the new branch, run the row count query below and compare with what you expect.
5. Copy the new branch's pooled connection string, set it as `DATABASE_URL` in the Portainer stack, and Update the stack. Check that migrate exited 0 and `/health` is ok.
6. Always use Preview data before Backup & Restore > Restore from history. On our child branches (staging, sandbox) it restores from production's history, not the branch's own.

```sql
SELECT 'users' AS table_name, count(*) AS rows FROM users
UNION ALL SELECT 'conversations', count(*) FROM conversations
UNION ALL SELECT 'messages', count(*) FROM messages
UNION ALL SELECT 'proposals', count(*) FROM proposals
UNION ALL SELECT 'approvals', count(*) FROM approvals
UNION ALL SELECT 'outcomes', count(*) FROM outcomes
UNION ALL SELECT 'agent_runs', count(*) FROM agent_runs;
```

## Findings

1. **App rollback fails across a migration.** Rolling back to v0.3.0 (dc6e18f) failed: its migrate container can't find revision 0007 (`agent_jobs`, added in #209) and exits 1. A rollback only works to a release that already knows the current database schema. Follow-up: done. [Rollback](RUNBOOK.md#rollback) now says to roll back only to a release that knows the current schema, and to roll forward with a fix when the schema has moved.
2. **Portainer stack files drift from the repo.** The deploy workflow reuses the stack file stored in Portainer and only changes `IMAGE_TAG` and `RELEASE`. When `JOB_GRANT_KEY` was added to `deploy/product-stack.yml`, staging and production never got it, and the key was empty at runtime. Fixed by hand by pasting the repo's stack file into both stacks. Follow-up: done in [#266](https://github.com/FaizalJnu/OSPSD-TEAM-6/pull/266). The deploy now builds the update from the revision's own `deploy/product-stack.yml` and keeps every environment variable set in Portainer except `IMAGE_TAG` and `RELEASE`.
3. **Neon's Restore from history on a child branch uses production's history.** The preview at 9:45 showed 1 user and empty tables, which is production's data. Restoring would have overwritten sandbox with the wrong copy. The read-only preview caught it. Follow-up: runbook step 6 above. Owner: Debasmith (done in this doc).
4. **A Neon branch with an expiry can't have child branches.** Point-in-time branching from `sandbox` was blocked until its expiry was removed. Follow-up: runbook step 2 above. Owner: Debasmith (done in this doc).

## Teardown (Dec 9, after the drill)

- Portainer: deleted the `meeting-prep-sandbox` stack.
- Neon: deleted the branches `restore-20261209` and `sandbox`.
- Cloudflare: deleted the `dsm-sandbox` DNS record.
- nyc: removed `/opt/meeting-prep/sandbox`.
- Portainer: set the `proxy` network's access back to Administrators.

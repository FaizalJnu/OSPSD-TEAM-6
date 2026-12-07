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

## Not done

- Rollback step 4's `/health/providers` check. It needs the stack's `PRODUCT_API_KEY`.
- Rollback step 5 (`git revert`). It does not apply to the sandbox.

## Runbook gaps and what changed

| Gap found | What this change adds to [RUNBOOK.md](RUNBOOK.md) |
|---|---|
| 1. Quick facts listed only staging and production, not the sandbox. | A Sandbox column in [Quick facts](RUNBOOK.md#quick-facts), from `deploy/product-stack.yml` and `deploy/PRODUCT.md`. |
| 2. `/health` is served by `m1`, so it stayed ok while `api` was down. The symptom table had no row for that. | [First checks](RUNBOOK.md#first-checks) says `/health` can be ok while `api`, `web` or `agent` is down, and that the Portainer container check is required every time. New symptom row: `/health` ok, but a container is restarting or unhealthy, which goes to [Container crashing](RUNBOOK.md#container-crashing). |
| 3. Container crashing step 2 only said to add the variable. It did not cover a variable that is set in the stack but never reaches the container because the stack file key is wrong. | Step 2 of [Container crashing](RUNBOOK.md#container-crashing) now says what to do when the variable is already set: compare the keys in the stack Editor with `deploy/product-stack.yml`, fix a misspelled key, and update the stack without re-pull. |
| 4. Rollback step 1 assumed GitHub Actions deploys the environment. The sandbox is set up by hand, so the previous release had to be found from the `dev` runs. | [Rollback](RUNBOOK.md#rollback) has a section on finding the previous release for an environment that GitHub Actions does not deploy. |
| 5. Rollback step 4's `/health/providers` check needs the `PRODUCT_API_KEY` and was not run. | No runbook change. [First checks](RUNBOOK.md#first-checks) already says `/health/providers` needs the environment's `PRODUCT_API_KEY`. Listed under follow-ups. |
| 6. Rollback step 5 (`git revert`) does not apply to the sandbox. | Step 5 of [Rollback](RUNBOOK.md#rollback) now says it applies only to staging and production. |

## Follow-ups

- The sandbox is still on `7ee87c5ee55b0962a9201ed73f2bf718399c79a0` after the drill.
- The `/health/providers` check after the rollback was not run. It needs the
  sandbox stack's `PRODUCT_API_KEY`.

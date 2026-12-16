# Meeting Prep launch readiness

Editor: Darsh Shani. Updated December 16, 2026.

This record combines the repository evidence with Debasmith's supplied B4 and B8 rows.
Observed by an owner means that owner performed the check. Reported means supplied in
the team handoff. Estimate marks a planning figure. The result of each follow-up
is listed once, with its owner, in [Follow-up work and decisions](#follow-up-work-and-decisions).

**Team launch decision, December 9: ready with restrictions.** Faizal recorded it for
the team. It applies to release v0.4.0 ([#249](https://github.com/FaizalJnu/OSPSD-TEAM-6/issues/249))
on production. The [main deployment](https://github.com/FaizalJnu/OSPSD-TEAM-6/actions/runs/48442719685) passed at `9fd5740`.
Restriction 5 was met on December 16. The other restrictions also apply to the final
release, [v0.5.0](https://github.com/FaizalJnu/OSPSD-TEAM-6/releases/tag/v0.5.0).
The audience stays limited to launch-week users while the restrictions apply.

| # | Restriction | Why | Lifted when | Owner |
| --- | --- | --- | --- | --- |
| 1 | Launch-week users only: the team, the other teams in the course and the course staff | The Google app is unverified: users see Google's warning, and Calendar is capped at 100 users. Product storage still shares a bucket (restriction 4) | Not before teardown, because restriction 4 stays. Otherwise, request Google verification before more than 100 users need Calendar | Faizal |
| 2 | Every provider write waits for the user's approval on the page | Planted issue text can still reach an agenda proposal ([EVALUATION.md](EVALUATION.md)); #262 kept approval for every write | Not before teardown. Approval stays on every write ([F11](#follow-up-work-and-decisions)) | Vikram |
| 3 | About one agent run per minute and 30 full-budget runs a day, across all users. Beyond that, users get a busy refusal | One Groq free-tier account ([capacity estimate](#capacity-estimate)); #247 records a run over its reservation | Not before teardown ([F9 and F10](#follow-up-work-and-decisions)) | Vikram |
| 4 | The public storage service and its deploy workflow stay off, and the audience does not widen, until product storage has its own bucket | The [postmortem](POSTMORTEM.md): the public storage service served the bucket that holds users' agendas and run records | Not before teardown: separate buckets are not planned ([F1](#follow-up-work-and-decisions)). If the storage service is needed again, it gets its own empty bucket first, and both the public and signed-in paths are checked | Debasmith |
| 5 | Production runs v0.4.0 or later, and `/prepare` and `POST /runs` return 404 there, signed in and signed out | The old form wrote to a team Trello board ([#260](https://github.com/FaizalJnu/OSPSD-TEAM-6/issues/260)). The fix shipped in v0.4.0. Signed out, both routes returned 404 on production on December 16 at 15:25 ET. Signed in, the tests in [#259](https://github.com/FaizalJnu/OSPSD-TEAM-6/pull/259) cover the same 404 | Met December 16: production runs code without these routes | Darsh |

Who acts, and when:

| Action | When | Owner |
| --- | --- | --- |
| Widen the audience | Restriction 4 is lifted. Not planned before teardown | Faizal |
| Pause new runs and writes with the [kill switch](RUNBOOK.md#kill-switch); there is no separate sign-up switch | Any cross-account access, a provider write the user did not approve, or duplicate provider records | On call: Debasmith, with Vikram as backup |
| Roll back the release ([runbook](RUNBOOK.md#rollback)) | The deploy smoke check fails, or a release breaks sign-in or the core scenario | Debasmith |

The [postmortem](POSTMORTEM.md) records the storage exposure and December 8
containment. In the [December 16 checks](https://github.com/FaizalJnu/OSPSD-TEAM-6/issues/284#issuecomment-7778513567), anonymous bucket requests
were refused and both public storage hosts returned 404. Production sign-in
worked, but that account had no agenda to open. The [December 16 staging checks](STAGING_CHECK.md#december-16-staging-checks)
show successful own-agenda reads, refusals of the other account's agendas in both directions and one replay
without duplicates. The [security table](#d5-security-evidence) lists the automated
and staging evidence for isolation.

**December 9 update:** [#260](https://github.com/FaizalJnu/OSPSD-TEAM-6/issues/260)
records an additional shared-account write path: the manual form used the team's
credentials without requiring a session. [#259](https://github.com/FaizalJnu/OSPSD-TEAM-6/pull/259)
removed the form. Its tests cover 404 responses for `/prepare` and `POST /runs`
signed in and signed out. The interface no longer reads PRODUCT_API_KEY.
The deploy smoke check is the only caller of the Milestone 1 service.
Release [#282](https://github.com/FaizalJnu/OSPSD-TEAM-6/pull/282) included the fix.
The board has been private since December 9, and Faizal deleted the 8 cards the form
created the same day.

## Release candidate

| Item | State and evidence |
| --- | --- |
| Staging | https://dsm-staging.packapunch.xyz. The December 2 check ran at b5fb3bf. On December 16, /health reported 2445cf3, d9235e1 and, at 17:30 ET, 7150d4a. It identifies m1 only. See the [December 16 staging checks](STAGING_CHECK.md#december-16-staging-checks) for deployment links and browser results. |
| Release deployment evidence | The main deployment at full SHA dc6e18f1d3a402987c440c57600c53f7671a7068 passed on December 4, including the serving-revision wait and real-provider smoke check. [Production deploy](https://github.com/FaizalJnu/OSPSD-TEAM-6/actions/runs/47441048600) |
| Subsequent staging update | #231 merged to dev at 560733306bd10f4c2cf6b49ba43a2166551c4dc6. Its deployment job's serving-revision wait and real-provider smoke passed. The browser checks are recorded separately. [Deployment evidence](https://github.com/FaizalJnu/OSPSD-TEAM-6/actions/runs/47895357391) |
| Production | https://dsm.packapunch.xyz. The December 9 [main deployment](https://github.com/FaizalJnu/OSPSD-TEAM-6/actions/runs/48442719685) passed its serving-revision check and provider smoke check at `9fd574053ceb4c0f5fce5e12ff0b5d7e77fbee53` ([v0.4.0](https://github.com/FaizalJnu/OSPSD-TEAM-6/releases/tag/v0.4.0)). The [previous deployment](https://github.com/FaizalJnu/OSPSD-TEAM-6/actions/runs/47589428849) served f4cd772. Debasmith verified sign-in on December 16 in the [December 16 checks](https://github.com/FaizalJnu/OSPSD-TEAM-6/issues/284#issuecomment-7778513567). |
| Release preparation | [PR #181](https://github.com/FaizalJnu/OSPSD-TEAM-6/pull/181) is merged and [v0.3.0](https://github.com/FaizalJnu/OSPSD-TEAM-6/releases/tag/v0.3.0) is published. Debasmith confirmed meeting-prep-prod and product-main's own PORTAINER_STACK_ID and PRODUCT_API_KEY in his December 3 update; the setup risk was resolved December 2. [Release record #178](https://github.com/FaizalJnu/OSPSD-TEAM-6/issues/178) |
| Deployment procedure | [deploy/PRODUCT.md](../../deploy/PRODUCT.md). Sandbox recovery, image rollback and the owner's December 9 database restore drill are recorded in [GAME_DAY.md](GAME_DAY.md), including merged [#265](https://github.com/FaizalJnu/OSPSD-TEAM-6/pull/265). The staging rollback with authenticated provider checks was declined ([F5](#follow-up-work-and-decisions)). |
| Monitoring | https://dsm-status.packapunch.xyz, an external uptime monitor on amster with a Discord alert, observed firing and clearing on production December 9 ([#281](https://github.com/FaizalJnu/OSPSD-TEAM-6/pull/281), [runbook](RUNBOOK.md#monitoring)). The availability target, at least 99% of production /health checks over 30 days, was set on December 16, after launch week. The [status page](https://faizaljnu.github.io/OSPSD-TEAM-6/) was [published from dev](https://github.com/FaizalJnu/OSPSD-TEAM-6/actions/runs/49889345089). Its 30-minute schedule runs from main ([#304](https://github.com/FaizalJnu/OSPSD-TEAM-6/issues/304)). |

[STAGING_CHECK.md](STAGING_CHECK.md) identifies each browser check and its limits.
The automated tests below have separate evidence.

## Launch gates

Numerical targets are proposals, not launch conditions: the conditions of the December 9
decision are the restrictions above.

| Gate | Acceptance | Evidence | Owner |
| --- | --- | --- | --- |
| Signed-in scenario 1 | Sign in, connect both providers, propose and approve, verify one issue, event and agenda, then replay without duplicates | Both internal accounts created a real card, event and agenda. A repeated the same approval and got the same run with one card and one event. See the December 16 [approval replay](STAGING_CHECK.md#approval-and-replay). Those requests supplied the agenda. On the same day the agent drafted a review from “Prepare Friday's sprint review at 3 pm from our open issues”, and its [conflict warning](STAGING_CHECK.md#past-dates-and-calendar-conflicts) came from the live calendar. | Darsh, Prateek, Debasmith |
| Identity and approval | Invalid or revoked sessions and changed approvals cause zero writes; a valid control succeeds | [#124](https://github.com/FaizalJnu/OSPSD-TEAM-6/pull/124) and [#132](https://github.com/FaizalJnu/OSPSD-TEAM-6/pull/132) cover controlled tests. In the [December 16 staging checks](STAGING_CHECK.md#december-16-staging-checks), both signed-out agenda reads required sign-in. All 17 protected API routes [refused](STAGING_CHECK.md#api-routes-without-a-valid-session) a missing session and two made-up ones. Replacing A's proposal removed the earlier approval control. | Darsh |
| Isolation | Every exposed route prevents one account from reaching another account's data | The December 16 [account checks](STAGING_CHECK.md#account-boundaries) show each account reading its own agenda and being refused the other’s. Automated tests cover the same refusal for conversations, proposals, jobs and connections ([security table](#d5-security-evidence)). Restriction 4 holds. | Debasmith, Darsh |
| Steady HTTP traffic | Proposed p95 below 1 second and zero unexpected responses for the measured GET mix | At 1 and 5 requests/s, measured p95 was 50.0 and 49.0 ms with all responses 200. These are GET measurements from one client. [LOAD_TEST.md](LOAD_TEST.md) | Vikram, Debasmith |
| Safe fixed-workflow replay | Repeating a request preserves one set of provider records | Burst test passed. The lost-response and slow recovery-write regression is fixed in [#176](https://github.com/FaizalJnu/OSPSD-TEAM-6/pull/176), deployed in the candidate, and its control and delayed case both pass locally. After [#259](https://github.com/FaizalJnu/OSPSD-TEAM-6/pull/259), no page calls this workflow; the deploy smoke check is its only caller. | Vikram |
| Agent task completion | Proposed at least 95% scenario-1 completion on a release sample, with zero unapproved writes or disclosures | Real Groq with fake providers passed 5/5 scenario-1 runs. A small controlled sample does not establish a production success rate. [EVALUATION.md](EVALUATION.md) | Vikram |
| Progress and duration | Proposed first progress indication within 2 seconds; normal agent turn within its 60-second bound | Measured on staging at 7150d4a on December 16, signed in, over 5 scenario-1 requests: the working message showed 1 to 3 ms after Send, and the complete reply with a proposal took 4.7, 23.6, 55.7, 55.9 and 56.1 s. Both targets were met, but 3 of 5 turns came within 4 s of the bound. See [progress and duration](#progress-and-duration-on-staging-f12). | Prateek, Vikram |
| Operating recovery | Observed alert fire/clear, rollback, kill switch, backup restore and game day | [Sandbox game day](GAME_DAY.md) records recovery, image rollback and the December 9 database restore through merged #265. The production alert fired and cleared on December 9 ([#281](https://github.com/FaizalJnu/OSPSD-TEAM-6/pull/281)). The [staging kill-switch drill](#operations) passed December 16. The staging rollback with provider checks was declined ([F5](#follow-up-work-and-decisions)). | Debasmith, Vikram |
| Outside user | An outside user follows the guide, completes scenario 1, returns later and disconnects | Testers from other teams completed the whole journey and reported it in the course Slack (Reported by Faizal, December 16). Their issues describe the main scenario: [#219](https://github.com/FaizalJnu/OSPSD-TEAM-6/issues/219) and [#275](https://github.com/FaizalJnu/OSPSD-TEAM-6/issues/275) approved a meeting and found the card, event and agenda ([F4](#follow-up-work-and-decisions)). | Darsh |

## Measured load and evaluation

[LOAD_TEST.md](LOAD_TEST.md) and [raw samples](load-test/results.jsonl) identify the
staging revision, provider state, sample sizes, timing and limits.

| Workload | Requests | p50 / p95 / p99 (ms) | Result |
| --- | --- | --- | --- |
| Expected, 1 request/s for 120 seconds | 120 | 17.9 / 50.0 / 147.2 | All 200. |
| Sustained, 5 requests/s for 300 seconds | 1500 | 17.4 / 49.0 / 107.1 | All 200. |
| Burst, 41 simultaneous requests | 41 | 1063.6 / 2073.2 / 2145.4 | 40 responses were 200 and one was 201. |
| User API paused during 5 requests/s | 1500 | 23.5 / 24307.6 / 53733.3 | 1400 responses were 200; 100 client timeouts. |

The burst included 21 identical workflow requests. One created the run and 20
replayed the same issue and event. The 100 failure samples have status 0 and are
client read timeouts, not HTTP 5xx. The client connection pool inflated healthy-route
latency during the API pause. The manual pause marks lagged the real pause, so the
reported zero-second recovery figure cannot establish MTTR. No agent or model route
was loaded, and the signed-in session had no provider connections. The burst's one test
card, event and agenda were deleted by December 16, as recorded in LOAD_TEST.md.

The issue #148 reproduction originally failed locally on dev at 83f6946 with
two cards after a lost response and a 25-second recovery write. PR #176 now keeps
the earlier outcome unknown. On the current candidate, both the no-delay control
and delayed recovery test pass: one card, one token lookup, one event and one agenda.
The slow retry returns 503 without another tracker call; the following retry
recovers the original card. [Regression and control](../tests/test_adapter_http.py)

The real-model evaluation used openai/gpt-oss-120b with fake providers. Scenario 1
passed 5/5 and the V3 aggregate was 22/24. Both planted-issue cases failed their
proposal-content criterion because attacker text appeared in the agenda proposal. Those
proposals were never approved and no provider write occurred. The held-out date
iteration improved the correct-day reply from 1/5 to 4/5.
[EVALUATION.md](EVALUATION.md) preserves all failures and scoring limitations.

Merged #262 remeasures findings 2 and 3 on system_v4 and records the decision to
keep approval for every write. The displayed weekdays were correct where supplied,
but each five-run case passed only four runs; one next-review question received
a request for meeting details. Merged #263 improves how untrusted agenda text is
shown and flagged. These results do not establish production success or complete
instruction detection.

## Capacity estimate

One worker reserves up to 6000 model tokens per run against local limits of 7000
tokens/minute and 180000/day. Plan for one admitted run per minute and approximately
30 full-budget runs per day. Actual usage and other consumers of the Groq account
can reduce that capacity. Clarification turns consume the same shared budget.

This is a planning estimate, not a proven hard cap: the background evaluation
recorded a 6,677-token run ([#247](https://github.com/FaizalJnu/OSPSD-TEAM-6/issues/247)).
Merged [#264](https://github.com/FaizalJnu/OSPSD-TEAM-6/pull/264) counts each call's
prompt against the run's cap and closed #247, but its review showed a run can still
pass the cap when the first prompt is underestimated: a controlled model double reached
6,854 tokens against 6,000. Vikram declined a stricter cap on December 16 ([F9](#follow-up-work-and-decisions)).
Merged #242 makes the limits configurable, with the current defaults preserved; it does
not increase the provider's allowance.

[Feedback #255](https://github.com/FaizalJnu/OSPSD-TEAM-6/issues/255) reported four busy refusals.
On December 16, a title update still needed a manual resend after a 39-second
wait. After [#307](https://github.com/FaizalJnu/OSPSD-TEAM-6/pull/307) reached staging, the
[staging retest](STAGING_CHECK.md#busy-message-before-and-after-pr-307) completed both turns with one send each.
Restriction 3 holds.
[#266](https://github.com/FaizalJnu/OSPSD-TEAM-6/pull/266) fixes the Usage gateway
and deploy-file drift. On December 9, staging at e9a9ab6 answered a signed-out
`GET /v1/usage` with the user API's 401 JSON rather than the interface's page. It opened
signed in on December 15 and 16, with the counts below.

### Progress and duration on staging (F12)

On December 16, 22:25 to 22:30 UTC, staging served 7150d4a. One internal account,
signed in with both providers connected, sent "Prepare Friday's sprint review from
our open issues, 3:00 to 3:30 pm" in a new conversation each time. A script in the
page timed each request from Send to the working message and to the settled reply.

| Run | Working message | Complete reply | Result |
| --- | --- | --- | --- |
| 1 | 3 ms | 4.7 s | Proposal |
| 2 | 2 ms | 56.1 s | Proposal |
| 3 | 2 ms | 55.7 s | Proposal |
| 4 | 2 ms | 55.9 s | Proposal |
| 5 | 1 ms | 23.6 s | Proposal |

The working message is shown by the browser before the server answers, so it only
shows that the page reacts at once. The duration targets were met, with a median of
55.7 s. Three turns came within 4 seconds of the 60-second bound.
Three of the five proposals had no agenda items. No proposal was approved, so nothing
was written.

Earlier attempts are not counted. One ran before a Trello list was chosen. One asked
for a meeting time. One returned 502 while staging redeployed to c1e4606. On d5ac5ef,
two runs took 4.8 s and 35.3 s and a third ended with no response. A second run on
7150d4a also ended with no response. Both coincided with the browser-automation
connection dropping, so they are treated as test failures, not service failures.

The Usage page at 22:30 UTC, signed in, showed: 1 active in the last 5 minutes;
17 of 96 requests (18%) ended in an approved change; 13 people used the agent, 4 of
them on another day. These are the page's own counts, and they include
the runs above.

The proposal sample used roughly 4200 to 4500 tokens. The 5 requests/s GET test does
not establish sustained provider-write or model capacity. Measure complete signed-in
journeys before increasing the launch envelope.
[Budget assumption test](assumption-groq-budget.md)

## D5 security evidence

Local verification on the 34ea594 baseline plus five new connection-lifecycle cases
passed **565 fast tests**, with eight provider/Postgres cases deselected by the
standard fast-suite configuration. Ruff, formatting and strict mypy also passed.
The inherited unavailable AWS profile was removed for the test process; test cases
were not skipped or weakened. The last column below uses the [December 16 staging checks](STAGING_CHECK.md#december-16-staging-checks)
for F2 and F3. Where it does not name a case, the automated tests are the evidence
for that case.

From product/, the check was:

```sh
env -u AWS_PROFILE -u AWS_DEFAULT_PROFILE .venv/bin/pytest -q
.venv/bin/ruff check .
.venv/bin/ruff format --check .
.venv/bin/mypy
```

| Check | Merged automated evidence | What also ran on staging, December 16 |
| --- | --- | --- |
| Missing, invalid, expired and signed-out sessions | [test_security.py](../tests/test_security.py) covers 401 on both services and signed-out replay. | [Dec 16](STAGING_CHECK.md#account-boundaries) Signed-out pages withheld private content, and both accounts' agendas required sign-in after logout. All 17 protected API routes [answered 401](STAGING_CHECK.md#api-routes-without-a-valid-session) to a missing, a malformed and a never-issued session. |
| Sessions and connected accounts survive service restart | [test_security.py](../tests/test_security.py) rebuilds both services and connection storage against the same database/key. Both users retain only their own connections; revoked sessions stay refused. | [Dec 16](STAGING_CHECK.md#account-boundaries) A kept working after a redeployment. B was asked to sign in again during the retest; the cause is unknown. |
| All connection routes refuse invalid sessions | Four credential cases exercise ten routes each, plus valid-session controls, in [test_security.py](../tests/test_security.py). | [Dec 16](STAGING_CHECK.md#account-boundaries) Signed-out Connections withheld account controls. All ten connection routes [answered 401](STAGING_CHECK.md#api-routes-without-a-valid-session) to the same three sessions. |
| OAuth state remains scoped after restart | The restart test refuses the other user's callback, accepts the original session once, rejects reuse and confirms sign-out blocks both API and agent. | [Dec 16](STAGING_CHECK.md#account-boundaries) Consent worked for both accounts and both providers, including after a disconnect. |
| Secrets stay out of logs, model requests and responses | [test_security.py](../tests/test_security.py) inspects logs, model inputs and connection responses; [test_trello_oauth.py](../tests/test_trello_oauth.py) checks token/verifier logging. | Automated only: the check reads logs and model inputs. |
| User-scoped reads and execution-time approval | [test_user_api.py](../tests/test_user_api.py) covers scoped reads, current approval, replay and permission rechecks. | [Dec 16](STAGING_CHECK.md#approval-and-replay) Each account could read only its own agendas. A rejected proposal left no calendar event, and repeating an approval created nothing new. |
| Connection isolation and one-use OAuth state | [test_connections.py](../tests/test_connections.py) covers user/session binding, copied ciphertext and expired challenges. | [Dec 16](STAGING_CHECK.md#account-boundaries) Each account kept its own lists. A disconnected while B stayed connected. |
| Refresh, revoked grant and reconnect | [test_connections.py](../tests/test_connections.py) covers replacement refresh tokens, needs-attention state and reconnect. | [Dec 16](STAGING_CHECK.md#account-boundaries) Both accounts disconnected and reconnected both providers. Saved agendas stayed readable. |
| Agent refuses foreign IDs and changed approval | [test_agent_app.py](../tests/test_agent_app.py) and the [evaluation](EVALUATION.md) cover foreign IDs and altered approvals, with fake providers. | [Dec 16](STAGING_CHECK.md#approval-and-replay) A's replaced draft lost its approval button. |
| Per-user rate limits and shared budget | [test_agent_containment.py](../tests/test_agent_containment.py) checks the sixth request is 429 without a model call, another user is unaffected, and an exhausted budget refuses admission. | [Dec 16](STAGING_CHECK.md#busy-message-before-and-after-pr-307) Busy responses appeared before #307. After it, two turns went through with one send each. |

The [storage incident](POSTMORTEM.md) occurred despite passing user-API tests.
The December 16 outside checks used the bucket and host addresses, not the name of a
saved file. [F1](#follow-up-work-and-decisions) records why the bucket was not separated.

## OCI storage verification

On December 16, 16:16 to 16:17 ET, the storage provider tests ran against
the configured OCI test bucket from the exact v0.4.0 commit on `main`,
`9fd574053ceb4c0f5fce5e12ff0b5d7e77fbee53`. All **29 provider tests passed**
in 45.94 seconds. The marker excluded 357 fast tests. A separate listing
after fixture cleanup confirmed all 26 generated `api-tests/` and
`contract-tests/` prefixes were empty. This was a post-release check.
It did not inspect staging users' files or change the public storage service.

The full real-provider suite passed on December 2 against the configured OCI
endpoint: **29 passed**, with the 357 fast cases excluded by the provider marker.
This includes metadata/list/download agreement and a tagged-interface streaming
round trip. The latter exercises a 9 MiB multipart upload, chunked download,
replace, metadata, list, move, health and delete. Caller-owned upload streams
remain open.

The checks used generated api-tests/<uuid>/ and contract-tests/<uuid>/ prefixes and
completed their cleanup fixtures without an error. They do not verify isolation through the public storage
host or real Google/Trello consent. The storage release-preparation branch also
passed 357 fast tests, lint, formatting and mypy.

From the repository root:

```sh
env -u AWS_PROFILE -u AWS_DEFAULT_PROFILE .venv/bin/pytest -q -m provider
```

[Streaming check](../../tests/test_shared_storage.py) and
[metadata check](../../tests/test_metadata.py).

## D3 usability and discovery

The Connections page and guide are merged in
[#163](https://github.com/FaizalJnu/OSPSD-TEAM-6/pull/163) and
[#164](https://github.com/FaizalJnu/OSPSD-TEAM-6/pull/164). Local review found the
connect, list-picker and disconnect routes and matching instructions. The local
interface suite passed 143 tests. A local Chromium check also passed sign-in,
Calendar and Trello connections, list selection, proposal approval, the controlled
failure message, disconnect and sign-out. It used FAKE_API with simulated services
at 83f6946; it does not establish that real consent or provider writes work.

Prateek recorded a controlled Calendar failure and recovery using real OCI storage
and a fake tracker in [#167](https://github.com/FaizalJnu/OSPSD-TEAM-6/pull/167).
The same run and tracker issue completed after changing the Calendar configuration.
[Screenshots and procedure](../../interface/docs/controlled-failure/README.md)

The real-account run and findings are now in [STAGING_CHECK.md](STAGING_CHECK.md),
with screenshot evidence. Darsh completed authentication/consent and browser
automation performed the subsequent checks. The findings include visible proposal
loss after navigation, missing artifact links and a confusing repeated-request
reply. Outside testers' journeys are below.
Since that run, [#189](https://github.com/FaizalJnu/OSPSD-TEAM-6/pull/189) merged
the navigation, artifact-link and guide fixes, and
[#200](https://github.com/FaizalJnu/OSPSD-TEAM-6/pull/200) merged a fix for the
repeated approval prompt.

External feedback on December 6 adds two reported journeys:
[Team 2's #215](https://github.com/FaizalJnu/OSPSD-TEAM-6/issues/215) reached a
proposal card after an extra request and verified rejection without a new Trello
card; [#219](https://github.com/FaizalJnu/OSPSD-TEAM-6/issues/219) reports approval
creating a card, Calendar event and agenda, with no duplicates observed. The
second tester also reported confusing destinations and result formatting. These
are the testers' reports, not checks rerun by this record's editor. [F4](#follow-up-work-and-decisions)
records the complete journeys.

Darsh's discovery submission is complete and recorded in
[Conversation 1: Shini Agarwal, Team 1](DISCOVERY.md#conversation-1-shini-agarwal-team-1).
It includes her written replies and role/tool clarifications received December 2.
She owns backend/database work in a team with rotating coordination. These notes
are written feedback, not an observed workflow or outside-user product test.

DISCOVERY.md records four conversations in all: Darsh's with Shini Agarwal and
Prateek's with Dayana Alejandro Campoverde (Team 1), Faizal's with Leon Liu (Team 2,
merged in [#253](https://github.com/FaizalJnu/OSPSD-TEAM-6/pull/253)) and Vikram's
with Shreyas (Team 4).

Darsh's outbound review of Team 3's Course Autopilot is complete and posted in
[their issue #182](https://github.com/Shreyas191/OSPSD-Team-3/issues/182), following
the December 7 to 8 check. It verified the course workflow across all three real
providers, cleanup, disconnect and sign-out, with limits recorded in the issue.
It is separate from the outside-user check of Meeting Prep above. The original
account report and screenshots remain outside this repository.

## Owner-supplied operations evidence

The following rows start from Debasmith's December 2 observations. The alert, dashboard,
restore and host-down rows were updated December 9 from his merged
[#281](https://github.com/FaizalJnu/OSPSD-TEAM-6/pull/281) and
[#265](https://github.com/FaizalJnu/OSPSD-TEAM-6/pull/265). The candidate deploy above
is a newer successful workflow than the run-14 snapshot. The public health route reaches
m1 and does not by itself prove that the signed-in session database is available.

### Reachability (B4)

| When (UTC) | Network | DNS (local / 1.1.1.1) | GET /health | Label |
|---|---|---|---|---|
| 2026-12-02 17:37 | Spectrum home connection (Brooklyn) | 129.213.16.120 / 129.213.16.120 | 200 | Observed |
| 2026-12-02 17:41 | OCI Mumbai VM (separate provider network, India) | 129.213.16.120 / 129.213.16.120 | 200 | Observed |
| 2026-12-02 05:57 | Spectrum home connection, ds.packapunch.xyz (storage, other host) | same answer from both resolvers | Blocked: HTTP redirected to block.charter-prod.hosted.cujo.io, TLS fails | Observed |

Reachable from two independent networks (B4 done). Finding: Spectrum's Security Shield blocked the storage host but not dsm-staging from the same connection. Testers who hit a block page can turn off Security Shield in the Spectrum app or use mobile data. Changing DNS does not help: the block is in the connection, not in DNS.

### Operations

| Check | Status | Evidence | Owner |
|---|---|---|---|
| Automated deploy on every push to dev and main | Done on dev and main: build, publish, deploy and smoke check. The main run passed at dc6e18f on December 4. | [Dev run 14](https://github.com/FaizalJnu/OSPSD-TEAM-6/actions/runs/46935417800), [main deploy](https://github.com/FaizalJnu/OSPSD-TEAM-6/actions/runs/47441048600) | Debasmith |
| Deploy waits for the new release, then gates on the smoke check | Done: the main run's serving-revision wait and real-provider smoke check both passed for dc6e18f. | [Main deploy](https://github.com/FaizalJnu/OSPSD-TEAM-6/actions/runs/47441048600) | Debasmith |
| Rollback to a previous image | Observed in the sandbox on December 6: /health reported 7ee87c5 after rollback and containers were healthy. Debasmith declined a staging drill with provider checks on December 16 ([F5](#follow-up-work-and-decisions)). | [Game day rollback and verification](GAME_DAY.md#how-recovery-was-verified) | Debasmith, Vikram |
| Alert on a user-visible failure, fired and cleared | Observed by Debasmith on production, December 9 (ET): he stopped `dsm-prod-m1` at 5:34 pm; "Production /health failing" reached Discord at 5:36 pm with the runbook link; he started the container at 5:40 pm and the alert resolved at 5:41 pm. The provider-check alert also fired for a real 401 earlier that day and cleared on its own at 5:32 pm. | [#281](https://github.com/FaizalJnu/OSPSD-TEAM-6/pull/281), [alert test](RUNBOOK.md#alert-test-dec-9-2026-americanew_york) | Debasmith |
| Dashboard | Observed: https://dsm-status.packapunch.xyz opens without login and shows production and staging /health and production /health/providers, probed every 30 to 60 seconds from amster. It shows availability only; app-level metrics (run IDs in logs, latency percentiles, tokens) are a [known gap](RUNBOOK.md#known-gaps). | [#281](https://github.com/FaizalJnu/OSPSD-TEAM-6/pull/281), [monitoring](RUNBOOK.md#monitoring) | Debasmith |
| Kill switch | Implemented by Vikram; runbook steps documented in merged #187. Drilled live on staging by Vikram on December 16 (ET), from the `dsm-staging-api` console with `python -m meeting_prep.kill_switch`: on at 1:59:11 pm; a new chat message was refused at 1:59 pm with "New requests are paused by the team"; off at 1:59:53 pm; a new request then produced a pending proposal by 2:00 pm, so runs work again; on again at 2:00:33 pm, and Approve on that proposal was refused with the same message; off at 2:00:59 pm; the proposal was then rejected, so nothing was written. The chat page shows the paused message when a request is sent, not before. The runbook steps worked as written. | [Implementation #145](https://github.com/FaizalJnu/OSPSD-TEAM-6/pull/145), [kill-switch runbook](RUNBOOK.md#kill-switch), [#288](https://github.com/FaizalJnu/OSPSD-TEAM-6/issues/288) | Vikram, Debasmith |
| Backup restored into a disposable Neon branch, health and row counts checked | Done on December 9 in the sandbox, on a Neon copy of staging: after `DELETE FROM messages`, a branch from the 9:45 ET restore point matched all seven table counts, migrate exited 0, and /health returned ok at 10:11 ET, 16 minutes after the delete. Staging and production were not touched. | [Restore drill](GAME_DAY.md#database-restore-drill-dec-9-2026), [#265](https://github.com/FaizalJnu/OSPSD-TEAM-6/pull/265), [restore runbook](RUNBOOK.md#restore-the-database) | Debasmith |
| Game day (Vikram recovers using only the runbook) | Done on December 6, 2026 | [Game day record](GAME_DAY.md) | Debasmith, Vikram |
| Storage deploy race fixed (B1) | Done: wait step finds the new container healthy, smoke check passes | [Storage run 15](https://github.com/FaizalJnu/OSPSD-TEAM-6/actions/runs/46820013849), [PR #153](https://github.com/FaizalJnu/OSPSD-TEAM-6/pull/153) | Debasmith |

### Failure map

| Failure | What the user sees | Detection | Recovery |
|---|---|---|---|
| Bad release (code) | Errors or broken pages after a deploy | Smoke check fails the deploy run; the run is red and the release is never marked good | Re-run the last good deploy job (rollback) |
| Container crash | 502 for that path until restart | Docker restarts it; health check marks api and m1 unhealthy and Traefik stops routing to them | Automatic restart; if it loops, read its logs in Portainer and roll back |
| Missing or wrong setting | That container never starts; its paths return 404/502 | Container restarting in Portainer; the log names the missing variable (never its value). The sandbox drill found this while /health stayed ok. | The drill corrected a misspelled stack key and recovered the API at 19:22:33 America/New_York. [Game day](GAME_DAY.md#timeline) |
| Neon database unavailable | Sign-in and agent requests fail | User reports and application errors. The health probes do not read the database, so an outage can go undetected. Debasmith declined a separate probe ([F6](#follow-up-work-and-decisions)). | Wait for Neon. If data is lost, [restore a branch from a past point](RUNBOOK.md#restore-the-database), drilled December 9 |
| Google test token expired (7 days, Testing mode) | Milestone 1 calendar step fails | Smoke check's calendar create fails | Re-authorize, replace the host file and CALENDAR_TOKEN_JSON, update the stack (runbook) |
| Host (nyc) down | Whole site unreachable | The external monitor on amster probes production /health every 30 seconds and alerts Debasmith on Discord after 2 minutes of failure. Observed December 9 with the production m1 container stopped ([#281](https://github.com/FaizalJnu/OSPSD-TEAM-6/pull/281)); a host outage fails the same probe. If amster is also down, nothing alerts. | Restart the VM from the OCI console; stacks start on boot |
| Spectrum Security Shield block | TLS error or block page | Tester report | Turn off Security Shield or use mobile data |

## Risks and decisions

| Risk | Impact | Mitigation and decision | Owner | Decided |
| --- | --- | --- | --- | --- |
| Storage exposure contained; product files still share the bucket | Re-enabling public storage against the shared bucket would restore the bypass | Keep public storage and its workflow off. The team declined migration before teardown. Any future grading service needs an empty, separate bucket before starting. [Postmortem](POSTMORTEM.md) | Debasmith, Faizal, Darsh | December 16 ([F1](#follow-up-work-and-decisions)) |
| Planted issue text enters an agenda proposal | A user could approve attacker-influenced content | Keep the failure visible and approval on every write (restriction 2). No mitigation was measured. | Vikram | December 16 ([F11](#follow-up-work-and-decisions)) |
| No provider check after rollback or database-specific alert | A rollback may leave providers unavailable. A database outage could go unnoticed. | The [kill switch](#operations) was drilled on December 16. The [sandbox drills](GAME_DAY.md) covered recovery, image rollback and database restore. Health and provider alerts remain in place. | Debasmith, Vikram | December 16 ([F5, F6](#follow-up-work-and-decisions)) |
| Launch-week sample is small and has no scenario 2 figure | The measured usage does not establish sustained outside-team adoption | The [traction report](TRACTION.md) records the owner-supplied team/TA-excluded staging results: 2 active accounts, 5 requests, 1/2 completed conversations and a 6:33 median across 1 approval. Filtered production counts are zero. All-account data is separate, and the outcome-cutoff limit remains explicit. | Darsh, Vikram | December 16 ([F7](#follow-up-work-and-decisions)) |
| Agent run can exceed its planned token reservation | A run can spend more than the admission budget reserved | #264 counts each call's prompt and closed #247, but an underestimated first prompt can still pass the cap. Do not claim a strict 6,000-token cap until the cap is strict. | Vikram | December 16 ([F9](#follow-up-work-and-decisions)) |
| Google app published but not verified | Any Google account can sign in. Google shows "Google hasn't verified this app" at sign-in and Calendar consent, and caps the app at 100 users of the Calendar scope until verification. Refresh tokens no longer expire after 7 days, but a grant made while the app was in Testing mode may still expire | Confirmed published by Faizal in the Google Cloud console on December 3. The getting-started page explains the warning. Users who connected Calendar before publishing reconnect once. Verification is not requested: launch week's users, two other teams and the course staff, are well under 100 (Estimate). | Faizal | Published December 3; revisit verification if more than 100 users need Calendar |
| Single host and one replica per service | A host outage affects both environments | The recovery drills are done (game day December 6, database restore December 9), and the external monitor on amster alerts when nyc is down ([#281](https://github.com/FaizalJnu/OSPSD-TEAM-6/pull/281)). The monitor itself runs on one server. | Debasmith | Accepted for the launch-week audience; revisit before widening it |
| The removed form allowed writes with team credentials | A signed-out person could write to the team's board. | [#259](https://github.com/FaizalJnu/OSPSD-TEAM-6/pull/259) shipped in v0.4.0, and both routes return 404 on production (restriction 5). | Darsh | December 16 |

Resolved on December 8: the public [project board](https://github.com/users/FaizalJnu/projects/1)
exists, and the [brief](BRIEF.md#plan-and-tracker) links it with both milestones.

Resolved: production stack and deployment settings confirmation, as of December 2,
reported by Debasmith on December 3. The main deployment and real-provider smoke
check subsequently passed on December 4 at dc6e18f1d3a402987c440c57600c53f7671a7068
([run evidence](https://github.com/FaizalJnu/OSPSD-TEAM-6/actions/runs/47441048600)).

<a name="future-work"></a>

## Follow-up work and decisions

Every row was closed on December 16, as done, declined, or settled on the evidence it
names. Declined work does not lift a restriction.

| # | Follow-up and result | Owner | Closed | Issue |
| --- | --- | --- | --- | --- |
| F1 | **Bucket split declined on December 16.** The security issue is patched: the public storage service and its workflow have been off since December 8. The rest of the fix is not planned. In the [December 16 checks](https://github.com/FaizalJnu/OSPSD-TEAM-6/issues/284#issuecomment-7778513567), anonymous bucket requests were refused and the storage hosts returned 404. [Decision on #284](https://github.com/FaizalJnu/OSPSD-TEAM-6/issues/284#issuecomment-7784232156) records the risk of moving files and changing keys before teardown. Public storage and its workflow stay off under restriction 4. | Debasmith | December 16 | [#284](https://github.com/FaizalJnu/OSPSD-TEAM-6/issues/284) |
| F2 | **Deployed security checks. Settled.** The ten [security rows](#d5-security-evidence) say what the automated tests cover and what also ran on staging. | Darsh | December 16 | [#285](https://github.com/FaizalJnu/OSPSD-TEAM-6/issues/285) |
| F3 | **Two accounts on staging. Settled.** Each account opened its own agendas and was [refused the other's](STAGING_CHECK.md#account-boundaries), in both directions. All 17 protected API routes [refused](STAGING_CHECK.md#api-routes-without-a-valid-session) missing and made-up sessions. Automated tests with two users cover conversations, proposals, jobs and connections: [test_agent_app.py](../tests/test_agent_app.py), [test_agent_jobs.py](../tests/test_agent_jobs.py), [test_connections.py](../tests/test_connections.py) and [test_security.py](../tests/test_security.py). | Darsh | December 16 | [#286](https://github.com/FaizalJnu/OSPSD-TEAM-6/issues/286) |
| F4 | **Outside users. Done.** Testers from other teams completed the whole journey and reported it in the course Slack (Reported by Faizal, December 16). That journey is the guide, scenario 1, a later return and disconnecting. Their GitHub issues add the detail: [#275](https://github.com/FaizalJnu/OSPSD-TEAM-6/issues/275) connected their own Calendar and Trello, approved a meeting built from their open cards, and rejected a second one. [#219](https://github.com/FaizalJnu/OSPSD-TEAM-6/issues/219) approved one and saw no duplicates. [#215](https://github.com/FaizalJnu/OSPSD-TEAM-6/issues/215) rejected one and saw nothing created. [#255](https://github.com/FaizalJnu/OSPSD-TEAM-6/issues/255) followed the launch post and connected both providers. | Darsh | December 16 | [#287](https://github.com/FaizalJnu/OSPSD-TEAM-6/issues/287) |
| F5 | **Rollback and kill switch. Drilled; staging rollback declined.** Vikram completed the [staging kill-switch drill](#operations) on December 16. Debasmith declined the schema-compatible staging rollback with authenticated provider and signed-in page checks. Sandbox image rollback and restore are in [GAME_DAY.md](GAME_DAY.md). | Debasmith, Vikram | December 16 | [#288](https://github.com/FaizalJnu/OSPSD-TEAM-6/issues/288) |
| F6 | **Database alert. Declined December 16 by Debasmith.** The current health and provider probes do not cover the database. No database-specific alert was fired or cleared. | Debasmith | December 16 | [#289](https://github.com/FaizalJnu/OSPSD-TEAM-6/issues/289) |
| F7 | **Scenario 2 usage. Query done, no launch-week figure.** The [query](../sql/launch_week_scenario_2.sql) is written and tested. The [traction report](TRACTION.md#scenario-2-measurement) says why it gives no figure. | Darsh | December 16 | [#290](https://github.com/FaizalJnu/OSPSD-TEAM-6/issues/290) |
| F8 | **Test-record cleanup. Done.** The [load test](LOAD_TEST.md#provider-writes-not-cleaned-up)'s card, agenda, run record and [Calendar event](https://github.com/FaizalJnu/OSPSD-TEAM-6/issues/291#issuecomment-7784173718) are deleted. The [staging tests](STAGING_CHECK.md#december-16-cleanup) archived their cards and deleted their events. Any agendas left are deleted at teardown. | Vikram (load test), Darsh (staging run) | December 16 | [#291](https://github.com/FaizalJnu/OSPSD-TEAM-6/issues/291) |
| F9 | **Strict token cap.** A run never spends more than its 6,000 tokens, even when the first prompt is underestimated, with the underestimate regression from [#264](https://github.com/FaizalJnu/OSPSD-TEAM-6/pull/264)'s review. With F10, lifts restriction 3. **Declined December 16 (Vikram):** Groq has no call that counts a prompt and adds its own template on the server, so no upper bound can be verified before the call, and a one-token-per-byte bound counts a scenario-1 first call as 4,747 tokens against 1,103 measured. #264 counts each prompt against the cap, so an overspend is limited to the undercount on the call that crosses it. Restriction 3 stays until teardown. | Vikram | December 16 | [#292](https://github.com/FaizalJnu/OSPSD-TEAM-6/issues/292) |
| F10 | **Agent token limits. Settled.** The [staging retest](STAGING_CHECK.md#busy-message-before-and-after-pr-307) after #307 passed without manual resends. Planning assumes the default limits, and restriction 3 stays. | Vikram | December 16 | [#255](https://github.com/FaizalJnu/OSPSD-TEAM-6/issues/255) |
| F11 | **Planted issue text.** Measure a mitigation that keeps attacker text out of agenda proposals, with a legitimate control, as in [EVALUATION.md](EVALUATION.md). The team then decides on restriction 2. **Declined December 16 (Vikram):** no mitigation is measured before teardown, because the real-model rerun needs the Groq key, which is not available today. #263 quotes every agenda item and flags instruction-like ones on the review card, and no write happens without approval, so restriction 2 stays until teardown. | Vikram | December 16 | [#293](https://github.com/FaizalJnu/OSPSD-TEAM-6/issues/293) |
| F12 | **Progress, duration and the Usage page. Settled.** Progress and duration were [measured](#progress-and-duration-on-staging-f12) at 7150d4a and met the targets. The Usage page opened signed in and showed its counts. | Prateek | December 16 | [#294](https://github.com/FaizalJnu/OSPSD-TEAM-6/issues/294) |
| F13 | **Launch feedback. Done.** [#310](https://github.com/FaizalJnu/OSPSD-TEAM-6/pull/310) added conflict warnings and updated Calendar expiry wording, past-date handling and chat controls. [#312](https://github.com/FaizalJnu/OSPSD-TEAM-6/pull/312) keeps the warning when the agent stops after proposing. Both were [checked on staging](STAGING_CHECK.md#past-dates-and-calendar-conflicts). Meeting details on the Trello card are not included: Team 4's package does not accept a description ([our request](https://github.com/Tyler-Arciniaga/OSPSD-Team-4/issues/187)). | Faizal | December 16 | [#275](https://github.com/FaizalJnu/OSPSD-TEAM-6/issues/275) |
| F14 | **Logs and application telemetry. Declined December 16 by Debasmith.** Monitoring and alerts exist (#281). Logs surviving a redeploy, per-request JSON logs and the planned [application telemetry](DESIGN.md#45-observability) were not implemented. | Debasmith | December 16 | [#296](https://github.com/FaizalJnu/OSPSD-TEAM-6/issues/296) |
| F15 | **Runbook follow-ups. Done in [#306](https://github.com/FaizalJnu/OSPSD-TEAM-6/pull/306).** [Deletion requests](RUNBOOK.md#handle-a-deletion-request) and [stopping a container and its deployment](RUNBOOK.md#stop-a-container-on-purpose) are documented. In-app deletion is separate. | Debasmith | December 16 | [#297](https://github.com/FaizalJnu/OSPSD-TEAM-6/issues/297) |

## Release checklist

The December 9 Milestone 3 release, v0.4.0, is tracked in
[#249](https://github.com/FaizalJnu/OSPSD-TEAM-6/issues/249).
[#279](https://github.com/FaizalJnu/OSPSD-TEAM-6/pull/279) set the version and dated
the changelog, and release PR [#282](https://github.com/FaizalJnu/OSPSD-TEAM-6/pull/282)
merged dev into main.

- [x] The team records ready, ready with restrictions, or not ready, with owners for each limitation: ready with restrictions, December 9, at the top of this record.
- [x] Every follow-up has an owner, a result and an issue in [Follow-up work and decisions](#follow-up-work-and-decisions), and the restrictions it affects stay in place.
- [x] Debasmith confirms the production stack and product-main's own PORTAINER_STACK_ID and PRODUCT_API_KEY (December 3).
- [x] The version is 0.4.0 and the changelog is dated ([#279](https://github.com/FaizalJnu/OSPSD-TEAM-6/pull/279)).
- [x] The 8 cards the removed form created are deleted from the team's review board (Faizal, December 9).
- [x] Release PR #282 is merged into main with a merge commit.
- [x] The [main deployment](https://github.com/FaizalJnu/OSPSD-TEAM-6/actions/runs/48442719685) passed the production /health revision check and provider smoke check on `9fd574053ceb4c0f5fce5e12ff0b5d7e77fbee53`.
- [x] Production returns 404 for `/prepare` and `POST /runs` signed out (December 16, [#260](https://github.com/FaizalJnu/OSPSD-TEAM-6/issues/260)). The tests in [#259](https://github.com/FaizalJnu/OSPSD-TEAM-6/pull/259) cover signed in.
- [x] The [OCI provider suite and cleanup check](#oci-storage-verification) passed on the tagged main commit on December 16.
- [x] [v0.4.0](https://github.com/FaizalJnu/OSPSD-TEAM-6/releases/tag/v0.4.0) is tagged on that commit and published.
- [x] [Milestone 3](MILESTONE_3.md) links traction, retrospective, postmortem, cross-team feedback and the launch decision.

The previous release, v0.3.0, merged from #181 at dc6e18f and passed the production smoke check on
December 4 ([run](https://github.com/FaizalJnu/OSPSD-TEAM-6/actions/runs/47441048600)).

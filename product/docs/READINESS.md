# Meeting Prep launch readiness

Editor: Darsh Shani. Updated December 9, 2026.

This record combines the repository evidence with Debasmith's supplied B4 and B8 rows.
Observed by an owner means that owner performed the check. Reported means supplied in
the team handoff. Estimate marks a planning figure that has not been measured. Work that
is not done yet is listed once, with an owner and a date, in [Future work](#future-work).

**Team launch decision, December 9: ready with restrictions.** Faizal recorded it for
the team. It applies to release v0.4.0 ([#249](https://github.com/FaizalJnu/OSPSD-TEAM-6/issues/249))
on production. Production serves f4cd772 today, which still has the removed form, so
restriction 5 holds until v0.4.0 is deployed there. The audience stays at launch week's
users while the restrictions below are open. Each has an owner and the condition that
lifts it.

| # | Restriction | Why | Lifted when | Owner |
| --- | --- | --- | --- | --- |
| 1 | Launch-week users only: the team, the other teams in the course and the course staff | The Google app is unverified: users see Google's warning, and Calendar is capped at 100 users. Storage separation (restriction 4) is unverified | Restrictions 4 and 5 are lifted. Request Google verification before more than 100 users need Calendar | Faizal |
| 2 | Every provider write waits for the user's approval on the page | Planted issue text can still reach an agenda proposal ([EVALUATION.md](EVALUATION.md)); #262 kept approval for every write | A mitigation is measured with a legitimate control ([future work F11](#future-work)) and the team then decides; until then approval stays on every write | Vikram |
| 3 | About one agent run per minute and 30 full-budget runs a day, across all users. Beyond that, users get a busy refusal | One Groq free-tier account ([capacity estimate](#capacity-estimate)); #247 records a run over its reservation | A run cannot pass its token cap and the deployed limits are raised within a confirmed provider allowance ([future work F9 and F10](#future-work)) | Vikram |
| 4 | The public storage service and its deploy workflow stay off, and the audience does not widen, until product storage has its own bucket | The [postmortem](POSTMORTEM.md): the public storage service served the bucket that holds users' agendas and run records | Grading storage gets its own empty bucket, product storage is separate, and both the public and signed-in paths are checked ([future work F1](#future-work)) | Debasmith |
| 5 | Production runs v0.4.0, and `/prepare` and `POST /runs` return 404 there, signed in and signed out | Production still serves the removed form, which writes with the team's accounts ([#260](https://github.com/FaizalJnu/OSPSD-TEAM-6/issues/260)) | Both 404 checks pass on production after the v0.4.0 deploy | Darsh |

Who acts, and when:

| Action | When | Owner |
| --- | --- | --- |
| Widen the audience | Restrictions 4 and 5 are lifted | Faizal |
| Pause new runs and writes with the [kill switch](RUNBOOK.md#kill-switch); there is no separate sign-up switch | Any cross-account access, a provider write the user did not approve, or duplicate provider records | On call: Debasmith, with Vikram as backup |
| Roll back the release ([runbook](RUNBOOK.md#rollback)) | The deploy smoke check fails, or a release breaks sign-in or the core scenario | Debasmith |

The evidence behind the decision: the [postmortem](POSTMORTEM.md) records confirmed
access through the public storage service and reported containment on December 8. The
storage deployment workflow is verified disabled on GitHub; the separate private bucket
and its live access check are future work. A one-account staging write journey is
recorded; context reading and the deployed security checks are future work. External
feedback reports a completed staging workflow; an outside user's return visit and
disconnect are future work. Production serves f4cd772 ([#193](https://github.com/FaizalJnu/OSPSD-TEAM-6/pull/193)),
deployed December 5 with a passing smoke check; the v0.3.0 release (dc6e18f) first
reached production on December 4.

**December 9 update:** [#260](https://github.com/FaizalJnu/OSPSD-TEAM-6/issues/260)
records an additional shared-account write path: the manual form used the team's
credentials without requiring a session. [#259](https://github.com/FaizalJnu/OSPSD-TEAM-6/pull/259)
removes the form from `dev`. Its tests show `/prepare` and `POST /runs` return 404
signed in and signed out, and the interface no longer reads PRODUCT_API_KEY, so it
can act only as the signed-in person. The deploy smoke check is now the only caller
of the Milestone 1 service. Production keeps serving the form until v0.4.0 is
deployed there from release [#282](https://github.com/FaizalJnu/OSPSD-TEAM-6/pull/282);
both 404 checks on production then lift restriction 5.
The board has been private since December 9, and Faizal deleted the 8 cards the form
created the same day.

## Release candidate

| Item | State and evidence |
| --- | --- |
| Staging | https://dsm-staging.packapunch.xyz. The browser report records health ok and revision b5fb3bf276b016558034349f52202e947b7a2b7c. Public /health reaches m1 and does not independently identify every container. [Staging evidence](STAGING_CHECK.md) |
| Release deployment evidence | The main deployment at full SHA dc6e18f1d3a402987c440c57600c53f7671a7068 passed on December 4, including the serving-revision wait and real-provider smoke check. [Production deploy](https://github.com/FaizalJnu/OSPSD-TEAM-6/actions/runs/47441048600) |
| Subsequent staging update | #231 merged to dev at 560733306bd10f4c2cf6b49ba43a2166551c4dc6. Its deployment job's serving-revision wait and real-provider smoke passed. This does not replace the live browser or two-account checks. [Deployment evidence](https://github.com/FaizalJnu/OSPSD-TEAM-6/actions/runs/47895357391) |
| Production | https://dsm.packapunch.xyz. Serves main at f4cd772c16a772c83db624c53a3f8ff7fab763ab ([#193](https://github.com/FaizalJnu/OSPSD-TEAM-6/pull/193), documentation changes after v0.3.0), deployed December 5; its serving-revision wait and real-provider smoke check passed. On December 9, /health returned 200 with that commit. The v0.3.0 release merge, dc6e18f, was production's first deploy, on December 4. Debasmith's December 3 update also confirmed five healthy containers and working Google sign-in. [Evidence](https://github.com/FaizalJnu/OSPSD-TEAM-6/actions/runs/47589428849) |
| Release preparation | [PR #181](https://github.com/FaizalJnu/OSPSD-TEAM-6/pull/181) is merged and [v0.3.0](https://github.com/FaizalJnu/OSPSD-TEAM-6/releases/tag/v0.3.0) is published. Debasmith confirmed meeting-prep-prod and product-main's own PORTAINER_STACK_ID and PRODUCT_API_KEY in his December 3 update; the setup risk was resolved December 2. [Release record #178](https://github.com/FaizalJnu/OSPSD-TEAM-6/issues/178) |
| Deployment procedure | [deploy/PRODUCT.md](../../deploy/PRODUCT.md). Sandbox recovery, image rollback and the owner's December 9 database restore drill are recorded in [GAME_DAY.md](GAME_DAY.md), including merged [#265](https://github.com/FaizalJnu/OSPSD-TEAM-6/pull/265). The authenticated provider check after a rollback is [future work F5](#future-work). |
| Monitoring | https://dsm-status.packapunch.xyz, an external uptime monitor on amster with a Discord alert, observed firing and clearing on production December 9 ([#281](https://github.com/FaizalJnu/OSPSD-TEAM-6/pull/281), [runbook](RUNBOOK.md#monitoring)). The availability target, at least 99% of production /health checks over 30 days, was set on December 16, after launch week. The [status page](https://faizaljnu.github.io/OSPSD-TEAM-6/) shows its current value. |

The browser run and its screenshots establish the results described in
[STAGING_CHECK.md](STAGING_CHECK.md). Local simulated-provider results keep their
separate scope.

## Launch gates

Numerical targets are proposals, not launch conditions: the conditions of the December 9
decision are the restrictions above.

| Gate | Acceptance | Evidence and remaining work | Owner |
| --- | --- | --- | --- |
| Signed-in scenario 1 | Sign in, connect both providers, propose and approve, verify one issue, event and agenda, then replay without duplicates | Run f4429ea476c0 created one real card/event/agenda using supplied dummy text, and sign-out refused the protected read. This run did not cover context reading or replay; the outside-user check, [future work F4](#future-work), covers both. [Evidence](STAGING_CHECK.md) | Darsh, Prateek, Debasmith |
| Identity and approval | Invalid or revoked sessions and changed approvals cause zero writes; a valid control succeeds | [#124](https://github.com/FaizalJnu/OSPSD-TEAM-6/pull/124) and [#132](https://github.com/FaizalJnu/OSPSD-TEAM-6/pull/132) provide controlled tests. The two-account check on staging is [future work F3](#future-work). | Darsh |
| Isolation | Every exposed route prevents one account from reaching another account's data | User-API isolation tests are merged. Public storage was stopped as reported in [POSTMORTEM.md](POSTMORTEM.md), and its workflow is verified disabled. **Bucket separation and its live access check are [future work F1](#future-work); restriction 4 holds until then.** | Debasmith, Darsh |
| Steady HTTP traffic | Proposed p95 below 1 second and zero unexpected responses for the measured GET mix | At 1 and 5 requests/s, measured p95 was 50.0 and 49.0 ms with all responses 200. These are GET measurements from one client. [LOAD_TEST.md](LOAD_TEST.md) | Vikram, Debasmith |
| Safe fixed-workflow replay | Repeating a request preserves one set of provider records | Burst test passed. The lost-response and slow recovery-write regression is fixed in [#176](https://github.com/FaizalJnu/OSPSD-TEAM-6/pull/176), deployed in the candidate, and its control and delayed case both pass locally. After [#259](https://github.com/FaizalJnu/OSPSD-TEAM-6/pull/259), no page calls this workflow; the deploy smoke check is its only caller. | Vikram |
| Agent task completion | Proposed at least 95% scenario-1 completion on a release sample, with zero unapproved writes or disclosures | Real Groq with fake providers passed 5/5 scenario-1 runs. A small controlled sample does not establish a production success rate. [EVALUATION.md](EVALUATION.md) | Vikram |
| Progress and duration | Proposed first progress indication within 2 seconds; normal agent turn within its 60-second bound | The UI working state and loop limits exist. Measuring both on staging is [future work F12](#future-work). | Prateek, Vikram |
| Operating recovery | Observed alert fire/clear, rollback, kill switch, backup restore and game day | [Sandbox game day](GAME_DAY.md) records recovery, image rollback and the December 9 database restore through merged #265. The production alert fired and cleared on December 9 ([#281](https://github.com/FaizalJnu/OSPSD-TEAM-6/pull/281)). The provider check after a rollback and a live kill-switch drill are [future work F5](#future-work). | Debasmith, Vikram |
| Outside user | An outside user follows the guide, completes scenario 1, returns later and disconnects | [Feedback #219](https://github.com/FaizalJnu/OSPSD-TEAM-6/issues/219) reports approval creating a card, event and agenda on staging. Guide-only use, a return visit and provider disconnect are not established by that report; they are [future work F4](#future-work). | Darsh |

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
was loaded, and the signed-in session had no provider connections. One known burst
test card, event and agenda remain for cleanup, as recorded in LOAD_TEST.md.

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
6,854 tokens against 6,000. Making the cap strict is [future work F9](#future-work).
Merged #242 makes the limits configurable, with the current defaults preserved; it does
not increase the provider's allowance.

December 9 [feedback #255](https://github.com/FaizalJnu/OSPSD-TEAM-6/issues/255)
reports four busy refusals during one user's attempt: one user's previous turn can
fill the shared minute budget. Confirming the deployed limits, raising them within the
Groq allowance and replaying that conversation on staging is [future work F10](#future-work).
[#266](https://github.com/FaizalJnu/OSPSD-TEAM-6/pull/266) fixes the Usage gateway
and deploy-file drift. On December 9, staging at e9a9ab6 answered a signed-out
`GET /v1/usage` with the user API's 401 JSON rather than the interface's page; the
signed-in Usage page check is [future work F12](#future-work).

The proposal sample used roughly 4200 to 4500 tokens. The 5 requests/s GET test does
not establish sustained provider-write or model capacity. Measure complete signed-in
journeys before increasing the launch envelope.
[Budget assumption test](assumption-groq-budget.md)

## D5 security evidence

Local verification on the 34ea594 baseline plus five new connection-lifecycle cases
passed **565 fast tests**, with eight provider/Postgres cases deselected by the
standard fast-suite configuration. Ruff, formatting and strict mypy also passed.
The inherited unavailable AWS profile was removed for the test process; test cases
were not skipped or weakened. This is controlled evidence; the deployed checks in the
table below are [future work F2](#future-work), and the two-account check is F3.

From product/, the check was:

```sh
env -u AWS_PROFILE -u AWS_DEFAULT_PROFILE .venv/bin/pytest -q
.venv/bin/ruff check .
.venv/bin/ruff format --check .
.venv/bin/mypy
```

| Check | Merged automated evidence | Deployed check (future work F2) |
| --- | --- | --- |
| Missing, invalid, expired and signed-out sessions | [test_security.py](../tests/test_security.py) covers 401 on both services and signed-out replay. | Signed-out UI/agenda refusal observed in [staging evidence](STAGING_CHECK.md). The retained-old-token replay and the other cases: on staging |
| Sessions and connected accounts survive service restart | [test_security.py](../tests/test_security.py) rebuilds both services and connection storage against the same database/key. Both users retain only their own connections; revoked sessions stay refused. | On staging |
| All connection routes refuse invalid sessions | Four credential cases exercise ten routes each, plus valid-session controls, in [test_security.py](../tests/test_security.py). | On staging |
| OAuth state remains scoped after restart | The restart test refuses the other user's callback, accepts the original session once, rejects reuse and confirms sign-out blocks both API and agent. | With real consent |
| Secrets stay out of logs, model requests and responses | [test_security.py](../tests/test_security.py) inspects logs, model inputs and connection responses; [test_trello_oauth.py](../tests/test_trello_oauth.py) checks token/verifier logging. | On staging |
| User-scoped reads and execution-time approval | [test_user_api.py](../tests/test_user_api.py) covers scoped reads, current approval, replay and permission rechecks. | With two accounts |
| Connection isolation and one-use OAuth state | [test_connections.py](../tests/test_connections.py) covers user/session binding, copied ciphertext and expired challenges. | With two real provider accounts |
| Refresh, revoked grant and reconnect | [test_connections.py](../tests/test_connections.py) covers replacement refresh tokens, needs-attention state and reconnect. | With real consent |
| Agent refuses foreign IDs and changed approval | [Evaluation](EVALUATION.md) records the foreign-ID and altered-approval checks with fake providers. | On the release candidate |
| Per-user rate limits and shared budget | [test_agent_containment.py](../tests/test_agent_containment.py) checks the sixth request is 429 without a model call, another user is unaffected, and an exhausted budget refuses admission. | On the release candidate |

The storage incident was a separate isolation failure even while these user-API
tests passed. Containment is recorded in POSTMORTEM.md. The bucket separation
([future work F1](#future-work)) and the two-account check (F3: full cross-account
object, conversation, approval and connection substitution, plus the external
storage path) are future work.

## OCI storage verification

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
reply. A guide-only human usability run is not established by that evidence.
Since that run, [#189](https://github.com/FaizalJnu/OSPSD-TEAM-6/pull/189) merged
the navigation, artifact-link and guide fixes, and
[#200](https://github.com/FaizalJnu/OSPSD-TEAM-6/pull/200) merged a fix for the
repeated approval prompt. The guide-only run, which also exercises these fixes live,
is part of the outside-user check, [future work F4](#future-work).

External feedback on December 6 adds two reported journeys:
[Team 2's #215](https://github.com/FaizalJnu/OSPSD-TEAM-6/issues/215) reached a
proposal card after an extra request and verified rejection without a new Trello
card; [#219](https://github.com/FaizalJnu/OSPSD-TEAM-6/issues/219) reports approval
creating a card, Calendar event and agenda, with no duplicates observed. The
second tester also reported confusing destinations and result formatting. These
are the testers' reports, not checks rerun by this record's editor. Neither report
establishes the full guide-only signup, later return and disconnect check (F4).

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
| Rollback to a previous image | Observed in the sandbox on December 6: /health reported 7ee87c5 after rollback and containers were healthy. The authenticated /health/providers check was not run. A staging rollback with that check is [future work F5](#future-work). | [Game day rollback and verification](GAME_DAY.md#how-recovery-was-verified) | Debasmith, Vikram |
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
| Neon database unavailable | Sign-in and agent requests fail | User reports and application errors. The monitor's /health and /health/providers probes do not read the database, so no alert covers this; a database alert is [future work F6](#future-work). | Wait for Neon; if data is lost, [restore a branch from a past point](RUNBOOK.md#restore-the-database), drilled December 9 |
| Google test token expired (7 days, Testing mode) | Milestone 1 calendar step fails | Smoke check's calendar create fails | Re-authorize, replace the host file and CALENDAR_TOKEN_JSON, update the stack (runbook) |
| Host (nyc) down | Whole site unreachable | The external monitor on amster probes production /health every 30 seconds and alerts Debasmith on Discord after 2 minutes of failure. Observed December 9 with the production m1 container stopped ([#281](https://github.com/FaizalJnu/OSPSD-TEAM-6/pull/281)); a host outage fails the same probe. If amster is also down, nothing alerts. | Restart the VM from the OCI console; stacks start on boot |
| Spectrum Security Shield block | TLS error or block page | Tester report | Turn off Security Shield or use mobile data |

## Risks and decisions needed

| Risk | Impact | Mitigation or next decision | Owner | Due |
| --- | --- | --- | --- | --- |
| Storage exposure contained as reported; durable separation unverified | Re-enabling public storage against the shared bucket would restore the bypass | Keep public storage and its workflow off. Give any grading storage service its own empty bucket, separate product storage, and verify both public and signed-in paths. [Postmortem](POSTMORTEM.md) | Debasmith, Faizal, Darsh | December 16 ([F1](#future-work)) |
| Planted issue text enters an agenda proposal | A user could approve attacker-influenced content | Keep the failure visible and approval on every write (restriction 2), and measure a mitigation with a legitimate control. | Vikram | December 16 ([F11](#future-work)) |
| No live check of rollback with providers or of the kill switch; no database alert | A rollback or pause could be trusted without a live check, and a database outage alerts no one | The alert fired and cleared and the dashboard is up ([#281](https://github.com/FaizalJnu/OSPSD-TEAM-6/pull/281)); the database restore is drilled ([#265](https://github.com/FaizalJnu/OSPSD-TEAM-6/pull/265)); sandbox recovery and image rollback are in [GAME_DAY.md](GAME_DAY.md). | Debasmith, Vikram | December 16 ([F5, F6](#future-work)) |
| Launch-week sample is small; scenario-2 and closing-state results are unmeasured | The measured usage does not establish sustained outside-team adoption | The [traction report](TRACTION.md) records the owner-supplied team/TA-excluded staging results: 2 active accounts, 5 requests, 1/2 completed conversations and a 6:33 median across 1 approval. Filtered production counts are zero. All-account data is separate, and the outcome-cutoff limit remains explicit. Measuring scenario 2 is future work. | Darsh, Vikram | December 16 ([F7](#future-work)) |
| Agent run can exceed its planned token reservation | A run can spend more than the admission budget reserved | #264 counts each call's prompt and closed #247, but an underestimated first prompt can still pass the cap. Do not claim a strict 6,000-token cap until the cap is strict. | Vikram | December 16 ([F9](#future-work)) |
| Google app published but not verified | Any Google account can sign in. Google shows "Google hasn't verified this app" at sign-in and Calendar consent, and caps the app at 100 users of the Calendar scope until verification. Refresh tokens no longer expire after 7 days, but a grant made while the app was in Testing mode may still expire | Confirmed published by Faizal in the Google Cloud console on December 3. The getting-started page explains the warning. Users who connected Calendar before publishing reconnect once. Verification is not requested: launch week's users, two other teams and the course staff, are well under 100 (Estimate). | Faizal | Published December 3; revisit verification if more than 100 users need Calendar |
| Single host and one replica per service | A host outage affects both environments | The recovery drills are done (game day December 6, database restore December 9), and the external monitor on amster alerts when nyc is down ([#281](https://github.com/FaizalJnu/OSPSD-TEAM-6/pull/281)). The monitor itself runs on one server. | Debasmith | Accepted for the launch-week audience; revisit before widening it |
| Production still serves the removed form | Until the release, anyone, signed in or not, can still create cards with the team's Trello account on production. Faizal deleted the 8 cards it had created on December 9. | Release [#259](https://github.com/FaizalJnu/OSPSD-TEAM-6/pull/259) and check that `/prepare` and `POST /runs` return 404 on production, signed in and signed out. | Darsh | Release |

Resolved on December 8: the public [project board](https://github.com/users/FaizalJnu/projects/1)
exists, and the [brief](BRIEF.md#plan-and-tracker) links it with both milestones.

Resolved: production stack and deployment settings confirmation, as of December 2,
reported by Debasmith on December 3. The main deployment and real-provider smoke
check subsequently passed on December 4 at dc6e18f1d3a402987c440c57600c53f7671a7068
([run evidence](https://github.com/FaizalJnu/OSPSD-TEAM-6/actions/runs/47441048600)).

## Future work

Every check or fix that is not done yet is listed here once, with one owner, a due date
and an issue. Every row is due December 16, the day of the
[teardown](RUNBOOK.md#teardown), after which the deployed checks can no longer run.
F1 and F8 come first, because the deployed checks depend on them. A restriction stays
in place until the row that lifts it is done, and each result is recorded in the
section of this record that points to the row.

| # | Work, and how it is checked | Owner | Due | Issue |
| --- | --- | --- | --- | --- |
| F1 | **Private product bucket.** Grading storage gets its own empty bucket and product storage moves to a separate one, with a key that reaches only that bucket. Check from outside that the public storage path cannot read product files and the signed-in path still works. Lifts restriction 4. | Debasmith | December 16 | [#284](https://github.com/FaizalJnu/OSPSD-TEAM-6/issues/284) |
| F2 | **Deployed security checks.** The ten rows of the [security table](#d5-security-evidence), on staging, with real Google and Trello consent where the row says so. | Darsh | December 16 | [#285](https://github.com/FaizalJnu/OSPSD-TEAM-6/issues/285) |
| F3 | **Two-account check.** Two accounts on staging, each with its own provider connections. Each tries to read or act on the other's objects, conversations, approvals and connections, and the storage path is tried from outside; every attempt is refused and a same-account control succeeds. | Darsh | December 16 | [#286](https://github.com/FaizalJnu/OSPSD-TEAM-6/issues/286) |
| F4 | **Outside-user check.** Someone outside the team follows the getting-started guide alone, completes scenario 1 (context reading, approval, and one replay without duplicates), returns on a later day and disconnects both providers. | Darsh | December 16 | [#287](https://github.com/FaizalJnu/OSPSD-TEAM-6/issues/287) |
| F5 | **Rollback and kill-switch drills on staging.** Roll staging back one image that already knows the current schema, then check the authenticated /health/providers and a signed-in page (Debasmith). Turn the [kill switch](RUNBOOK.md#kill-switch) on, check that new runs and provider writes are refused, turn it off, and record the times (Vikram). Kill-switch half done December 16; times in [Operations](#operations). | Debasmith, Vikram | December 16 | [#288](https://github.com/FaizalJnu/OSPSD-TEAM-6/issues/288) |
| F6 | **Database alert.** A probe that needs the database, such as a signed-in user-API check, with an alert that is fired and cleared once on purpose. | Debasmith | December 16 | [#289](https://github.com/FaizalJnu/OSPSD-TEAM-6/issues/289) |
| F7 | **Scenario 2 usage.** Count "what's on for my next review" conversations in the launch-week window and add the result to the [traction report](TRACTION.md). | Darsh | December 16 | [#290](https://github.com/FaizalJnu/OSPSD-TEAM-6/issues/290) |
| F8 | **Test-record cleanup.** Remove the load test's card, event and agenda ([LOAD_TEST.md](LOAD_TEST.md#provider-writes-not-cleaned-up)) and staging run f4429ea476c0's agenda and run record ([cleanup](STAGING_CHECK.md#cleanup)), record what was removed, and select an active Trello list before F2 to F4 create anything. | Vikram (load test), Darsh (staging run) | December 16 | [#291](https://github.com/FaizalJnu/OSPSD-TEAM-6/issues/291) |
| F9 | **Strict token cap.** A run never spends more than its 6,000 tokens, even when the first prompt is underestimated, with the underestimate regression from [#264](https://github.com/FaizalJnu/OSPSD-TEAM-6/pull/264)'s review. With F10, lifts restriction 3. **Declined December 16 (Vikram):** Groq has no call that counts a prompt and adds its own template on the server, so no upper bound can be verified before the call, and a one-token-per-byte bound counts a scenario-1 first call as 4,747 tokens against 1,103 measured. #264 counts each prompt against the cap, so an overspend is limited to the undercount on the call that crosses it. Restriction 3 stays until teardown. | Vikram | December 16 | [#292](https://github.com/FaizalJnu/OSPSD-TEAM-6/issues/292) |
| F10 | **Agent token limits.** Confirm the deployed per-minute and per-day limits, raise them within the Groq allowance, and replay #255's conversation on staging without a busy refusal. | Vikram | December 16 | [#255](https://github.com/FaizalJnu/OSPSD-TEAM-6/issues/255) |
| F11 | **Planted issue text.** Measure a mitigation that keeps attacker text out of agenda proposals, with a legitimate control, as in [EVALUATION.md](EVALUATION.md). The team then decides on restriction 2. **Declined December 16 (Vikram):** no mitigation is measured before teardown, because the real-model rerun needs the Groq key, which is not available today. #263 quotes every agenda item and flags instruction-like ones on the review card, and no write happens without approval, so restriction 2 stays until teardown. | Vikram | December 16 | [#293](https://github.com/FaizalJnu/OSPSD-TEAM-6/issues/293) |
| F12 | **Progress, duration and the Usage page on staging.** Measure the time to the first progress indication and the full task duration against the proposed targets, and open the Usage page signed in and compare its counts with the database. | Prateek | December 16 | [#294](https://github.com/FaizalJnu/OSPSD-TEAM-6/issues/294) |
| F13 | **Launch feedback from [#275](https://github.com/FaizalJnu/OSPSD-TEAM-6/issues/275).** The Trello card carries the meeting time, the agenda items and a link to the agenda (Team 4's tracker package must accept a description first, [Tyler-Arciniaga/OSPSD-Team-4#187](https://github.com/Tyler-Arciniaga/OSPSD-Team-4/issues/187)); the proposal warns when the time overlaps an existing event; Connections stops showing the access token's date as the connection's expiry; and the agent checks a past date before asking about it. Each change comes with a test. | Faizal | December 16 | [#275](https://github.com/FaizalJnu/OSPSD-TEAM-6/issues/275) |
| F14 | **Logs and application telemetry.** Keep logs beyond a container's lifetime (Loki, or Docker log rotation that survives redeploys), and add the telemetry planned in [DESIGN.md](DESIGN.md#45-observability): per-step spans, metrics and one JSON log line per request. Checked by finding a past run's log lines after a redeploy. | Debasmith | December 16 | [#296](https://github.com/FaizalJnu/OSPSD-TEAM-6/issues/296) |
| F15 | **Runbook follow-ups from the [postmortem](POSTMORTEM.md#follow-ups).** A "Handle a deletion request" section, and a rule to also stop whatever deploys a container that is stopped on purpose. | Debasmith | December 16 | [#297](https://github.com/FaizalJnu/OSPSD-TEAM-6/issues/297) |

## Release checklist

The final Milestone 3 release, v0.4.0, is tracked in
[#249](https://github.com/FaizalJnu/OSPSD-TEAM-6/issues/249).
[#279](https://github.com/FaizalJnu/OSPSD-TEAM-6/pull/279) set the version and dated
the changelog, and release PR [#282](https://github.com/FaizalJnu/OSPSD-TEAM-6/pull/282)
merges dev into main.

- [x] The team records ready, ready with restrictions, or not ready, with owners for each limitation: ready with restrictions, December 9, at the top of this record.
- [x] Every check that is not done has an owner, a date and an issue in [Future work](#future-work), and the restrictions it affects stay in place until then.
- [x] Debasmith confirms the production stack and product-main's own PORTAINER_STACK_ID and PRODUCT_API_KEY (December 3).
- [x] The version is 0.4.0 and the changelog is dated ([#279](https://github.com/FaizalJnu/OSPSD-TEAM-6/pull/279)).
- [x] The 8 cards the removed form created are deleted from the team's review board (Faizal, December 9).
- [ ] Release PR #282 is merged into main with a merge commit.
- [ ] The production deploy and smoke check pass on that exact SHA, and production /health reports it.
- [ ] Production returns 404 for `/prepare` and `POST /runs`, signed in and signed out ([#260](https://github.com/FaizalJnu/OSPSD-TEAM-6/issues/260)).
- [ ] The real-provider tests pass against main.
- [ ] v0.4.0 is tagged on that commit, and its GitHub Release links the product, design, brief, tests, evaluation and this record.
- [ ] Brightspace submission includes the release URL and full SHA.
- [ ] Milestone 3 links [traction](TRACTION.md), [retrospective](RETROSPECTIVE.md), [postmortem](POSTMORTEM.md), cross-team feedback and the team's final decision.

The unchecked items are the remaining v0.4.0 release steps, in order. The previous
release, v0.3.0, merged from #181 at dc6e18f and passed the production smoke check on
December 4 ([run](https://github.com/FaizalJnu/OSPSD-TEAM-6/actions/runs/47441048600)).

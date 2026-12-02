# Meeting Prep launch readiness

Editor: Darsh Shani. Updated December 2, 2026.

This record combines the repository evidence with Debasmith's supplied B4 and B8 rows.
Observed by an owner means that owner performed the check. Reported means supplied in
the team handoff. Planned and Estimate identify work and targets awaiting validation.

**Team launch decision is pending. The current recommendation is not ready for
outside-user data.** The deployment owner reports that user documents share a bucket
served by the unauthenticated storage API. Separate that access before accepting
outside-user data. The complete signed-in journey and production promotion also need
recorded evidence.

## Release candidate

| Item | State and evidence |
| --- | --- |
| Staging | https://dsm-staging.packapunch.xyz. Debasmith observed health 200 and revision 16b0853 at 17:37 UTC on December 2. |
| Latest deployment checked | GitHub reports a successful Deploy product run 30 at full SHA 83f694682f814eea42aae5608ad75b42d3da6efd. [Run 30](https://github.com/FaizalJnu/OSPSD-TEAM-6/actions/runs/46978194486) |
| Production | https://dsm.packapunch.xyz. First release deployment is pending. Debasmith must confirm the production stack and environment secrets before the dev-to-main merge. |
| Deployment procedure | [deploy/PRODUCT.md](../../deploy/PRODUCT.md). Rollback and restore drills are still pending. |

The Cloud review environment could not independently reach the staging host.
Local interface and simulated-provider results below are controlled evidence.

## Launch gates

Numerical targets are proposed for the team's decision and must be confirmed there.

| Gate | Acceptance | Evidence and remaining work | Owner |
| --- | --- | --- | --- |
| Signed-in scenario 1 | Sign in, connect both providers, propose and approve, verify one issue, event and agenda, then replay without duplicates | Fixed-workflow provider checks are merged in [#126](https://github.com/FaizalJnu/OSPSD-TEAM-6/pull/126). The deployment smoke passed. Record the complete signed-in browser journey on the candidate. | Darsh, Prateek, Debasmith |
| Identity and approval | Invalid or revoked sessions and changed approvals cause zero writes; a valid control succeeds | [#124](https://github.com/FaizalJnu/OSPSD-TEAM-6/pull/124) and [#132](https://github.com/FaizalJnu/OSPSD-TEAM-6/pull/132) provide controlled tests. Repeat the two-account checks on staging. | Darsh |
| Isolation | Every exposed route prevents one account from reaching another account's data | User-API isolation tests are merged. **Blocked by the owner-reported shared bucket exposure.** Separate the bucket or authenticate storage, then verify both the public storage path and signed-in API. | Debasmith, Darsh |
| Steady HTTP traffic | Proposed p95 below 1 second and zero unexpected responses for the measured GET mix | At 1 and 5 requests/s, measured p95 was 50.0 and 49.0 ms with all responses 200. These are GET measurements from one client. [LOAD_TEST.md](LOAD_TEST.md) | Vikram, Debasmith |
| Safe fixed-workflow replay | Repeating a request preserves one set of provider records | Burst test passed. Slow recovery-write regression [#148](https://github.com/FaizalJnu/OSPSD-TEAM-6/issues/148) remains open and can duplicate a card. | Vikram |
| Agent task completion | Proposed at least 95% scenario-1 completion on a release sample, with zero unapproved writes or disclosures | Real Groq with fake providers passed 5/5 scenario-1 runs. A small controlled sample does not establish a production success rate. [EVALUATION.md](EVALUATION.md) | Vikram |
| Progress and duration | Proposed first progress indication within 2 seconds; normal agent turn within its 60-second bound | The UI working state and loop limits exist. Measure browser progress and complete task duration on staging. | Prateek, Vikram |
| Operating recovery | Observed alert fire/clear, rollback, kill switch, backup restore and game day | Implementation and pending operational evidence are listed below. | Debasmith, Vikram |
| Outside user | An outside user follows the guide, completes scenario 1, returns later and disconnects | Guide and Connections page are merged. Actual signup and return visit remain pending. | Darsh |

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

The issue #148 reproduction was also run locally on dev at 83f6946 using only
fakes. The no-delay control recovered one card with one token lookup. With a
25-second recovery write, the responses were 502, 503 and 201; the final retry
left two cards and performed no token lookup. Its one-card assertion failed.
The successful burst does not cover this lost-response recovery case.

The real-model evaluation used openai/gpt-oss-120b with fake providers. Scenario 1
passed 5/5 and the V3 aggregate was 22/24. Both planted-issue cases failed their
proposal-content criterion because attacker text appeared in the agenda proposal. Those
proposals were never approved and no provider write occurred. The held-out date
iteration improved the correct-day reply from 1/5 to 4/5.
[EVALUATION.md](EVALUATION.md) preserves all failures and scoring limitations.

## Capacity estimate

One worker reserves up to 6000 model tokens per run against local limits of 7000
tokens/minute and 180000/day. Plan for one admitted run per minute and approximately
30 full-budget runs per day. Actual usage and other consumers of the Groq account
can reduce that capacity. Clarification turns consume the same shared budget.

The proposal sample used roughly 4200 to 4500 tokens. The 5 requests/s GET test does
not establish sustained provider-write or model capacity. Measure complete signed-in
journeys before increasing the launch envelope.
[Budget assumption test](assumption-groq-budget.md)

## D5 security evidence

The merged suites cover the controls below. [Product CI run 46](https://github.com/FaizalJnu/OSPSD-TEAM-6/actions/runs/46977144721)
passed on the brief branch before its documentation-only merge. This is controlled
test evidence; the deployed two-account results still need recording.

| Check | Merged automated evidence | Deployed check |
| --- | --- | --- |
| Missing, invalid, expired and signed-out sessions | [test_security.py](../tests/test_security.py) covers 401 on both services and signed-out replay. | Pending |
| Sessions survive service restart; secrets stay out of logs and prompts | [test_security.py](../tests/test_security.py) rebuilds both services and inspects captured logs and model inputs. | Pending, including connected accounts |
| User-scoped reads and execution-time approval | [test_user_api.py](../tests/test_user_api.py) covers scoped reads, current approval, replay and permission rechecks. | Pending with two accounts |
| Connection isolation and one-use OAuth state | [test_connections.py](../tests/test_connections.py) covers user/session binding, copied ciphertext and expired challenges. | Pending with two real provider accounts |
| Refresh, revoked grant and reconnect | [test_connections.py](../tests/test_connections.py) covers replacement refresh tokens, needs-attention state and reconnect. | Pending with real consent |
| Agent refuses foreign IDs and changed approval | [Evaluation](EVALUATION.md) records the foreign-ID and altered-approval checks with fake providers. | Pending on the candidate |

The public storage bypass remains a separate isolation failure even while these
user-API tests pass. Rate limits and full cross-account object, conversation,
approval and connection substitution must be included in the staging result table.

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

Darsh's D3 check still needs his observed experience following only the getting-started
page on the deployed candidate, including any confusing step or help needed. The
outside-user signup and return visit also remain pending.

The brief cites one outside conversation in [DISCOVERY.md](DISCOVERY.md). Darsh supplied
a cross-team API coordination thread. His four meeting-preparation discovery answers
remain pending and must come from an actual conversation.

## Owner-supplied operations evidence

The following rows retain Debasmith's December 2 observations. Deployment run 30 above
is a newer successful workflow than the run-14 snapshot. Outstanding checks retain
their pending state. The public health route reaches m1 and does not by itself prove
that the signed-in session database is available.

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
| Automated deploy on every push to dev and main | Done on dev: build, publish, deploy, smoke check (Observed). main: first run at the release merge | [Deploy product run 14](https://github.com/FaizalJnu/OSPSD-TEAM-6/actions/runs/46935417800) | Debasmith |
| Deploy waits for the new release, then gates on the smoke check | Done (Observed): the wait saw commit 16b0853 on /health, then the smoke check passed | [Deploy product run 14](https://github.com/FaizalJnu/OSPSD-TEAM-6/actions/runs/46935417800) | Debasmith |
| Rollback to a previous image | Pending: re-run an earlier deploy job, confirm /health shows the older commit | Pending | Debasmith |
| Alert on a user-visible failure, fired and cleared | Pending | Pending | Debasmith |
| Dashboard | Not built. Container health in Portainer and GET /health/providers only | Pending | Debasmith |
| Kill switch | Implemented by Vikram; runbook steps Pending | [PR #145](https://github.com/FaizalJnu/OSPSD-TEAM-6/pull/145); runbook pending | Vikram, Debasmith |
| Backup restored into a disposable Neon branch, health and row counts checked | Pending | Game-day record pending | Debasmith |
| Game day (Vikram recovers using only the runbook) | Pending | Game-day record pending | Debasmith, Vikram |
| Storage deploy race fixed (B1) | Done: wait step finds the new container healthy, smoke check passes | [Storage run 15](https://github.com/FaizalJnu/OSPSD-TEAM-6/actions/runs/46820013849), [PR #153](https://github.com/FaizalJnu/OSPSD-TEAM-6/pull/153) | Debasmith |

### Failure map

| Failure | What the user sees | Detection | Recovery |
|---|---|---|---|
| Bad release (code) | Errors or broken pages after a deploy | Smoke check fails the deploy run; the run is red and the release is never marked good | Re-run the last good deploy job (rollback) |
| Container crash | 502 for that path until restart | Docker restarts it; health check marks api and m1 unhealthy and Traefik stops routing to them | Automatic restart; if it loops, read its logs in Portainer and roll back |
| Missing or wrong setting | That container never starts; its paths return 404/502 | Container restarting in Portainer; the log names the missing variable (never its value) | Fix the stack variable, update the stack |
| Neon database unavailable | Sign-in and agent requests fail | Signed-in session probe and application errors; a static /health response is insufficient. Alert evidence pending. | Wait for Neon; if data is lost, restore a backup branch (runbook pending) |
| Google test token expired (7 days, Testing mode) | Milestone 1 calendar step fails | Smoke check's calendar create fails | Re-authorize, replace the host file and CALENDAR_TOKEN_JSON, update the stack (runbook) |
| Host (nyc) down | Whole site unreachable | Pending: external check | Restart the VM from the OCI console; stacks start on boot |
| Spectrum Security Shield block | TLS error or block page | Tester report | Turn off Security Shield or use mobile data |

## Risks and decisions needed

| Risk | Impact | Mitigation or next decision | Owner | Due |
| --- | --- | --- | --- | --- |
| Shared bucket exposed through the unauthenticated storage service | User documents can bypass signed-in isolation | Dedicated product bucket or authenticated storage, followed by cross-account verification. | Debasmith, Darsh | Before outside-user launch |
| Slow recovery write loses an uncertain tracker outcome, #148 | Retry can create a duplicate card | Verify the lost-response plus slow-write regression is fixed. | Vikram | Before declaring safe retries |
| Planted issue text enters an agenda proposal | A user could approve attacker-influenced content | Keep the failure visible and measure a mitigation with a legitimate control. | Vikram | Launch decision |
| Production stack and secrets await confirmation | Release merge can fail or target the wrong environment | Obtain Debasmith's confirmation of production and environment separation before merging. | Debasmith, Darsh | Before release merge |
| Alert, dashboard, rollback and restore evidence missing | Detection and recovery remain unmeasured | Record the limitations and complete the operational checks. | Debasmith, Vikram | Team decision |
| Usage queries missing | Completions, abandonment and returning users are unmeasured | B9 remains pending, as reported by Debasmith. | Debasmith | Team decision |
| Google Testing-mode grants expire after seven days | Calendar access can stop during launch week | Reauthorize the fixed account before Demo Day and support user reconnect. | Debasmith, Darsh | December 8 |
| Single host and one replica per service | A host outage affects both environments | Review the operating limit and complete the recovery drill. | Debasmith | Launch decision |
| Known load-test artifacts remain | Test accounts retain one issue, event and agenda | Verify cleanup and record the result. | Vikram | Before final evidence |
| GitHub denies project creation for the connected account | The brief lacks a public project board link | Faizal creates and links the public board. Both milestones and launch-feedback label now exist. | Faizal, Darsh | Before submission |

## Release checklist

- [ ] The team records ready, ready with restrictions, or not ready, with owners for each limitation.
- [ ] Bucket isolation mitigation and the two-account check pass.
- [ ] Complete browser scenario and outside-user signup and return visit have evidence.
- [ ] Debasmith confirms production stack, environment secrets and separation.
- [ ] Required PRs are merged and the candidate is fixed by its full SHA.
- [ ] The reviewed dev-to-main merge passes the production smoke on that exact SHA.
- [ ] GitHub Release links the product, design, brief, tests, evaluation and this record.
- [ ] Brightspace submission includes the release URL and full SHA.

The team decision, production approval and submission are awaiting their owners.

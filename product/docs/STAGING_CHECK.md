# Staging verification, December 2 and 16, 2026

[December 16 results](#december-16-staging-checks) cover two accounts, replay and the busy message.

## December 2 check

Account owner: Darsh Shani, Team 6. Main provider checks took place at approximately
19:32 to 19:42 America/New_York on December 2 (December 3 UTC). Authentication
handoff time was not measured. This interval is not a task-latency measurement.

Darsh completed sign-in and Google/Trello consent. Browser automation inspected
and approved the dummy proposal, checked the provider objects and read the agenda.
The supplied report and screenshots were reviewed for this record. This establishes
functional verification with one internal account. Outside testers' reports are in
[READINESS.md](READINESS.md#d3-usability-and-discovery).

## Revision and records

| Item | Value |
| --- | --- |
| Staging | https://dsm-staging.packapunch.xyz/ |
| Revision reported by /health | b5fb3bf276b016558034349f52202e947b7a2b7c |
| Deployment workflow | [Successful product deploy](https://github.com/FaizalJnu/OSPSD-TEAM-6/actions/runs/46997670335) |
| Run | f4429ea476c0 |
| Title | OSPSD Team 6 D3 V1 Test 20261203-A |
| Meeting | December 4, 2026, 15:00 to 15:30 America/New_York (20:00 to 20:30 UTC) |
| Trello list | D3 V1 disposable test list, 6b10b90a72f20ba33ca03f9c |
| Card | 6b10b98b86c2342909a33180; [private card link](https://trello.com/c/EHDWTz1k/1-review-ospsd-team-6-d3-v1-test-20261203-a-f4429ea476c0) |
| Calendar event | frgvborbsuuqsens1fmo2couo4 |
| Agenda logical path | /reviews/2026-12-04-ospsd-team-6-d3-v1-test-20261203-a-f4429ea476c0.md |
| Run-record logical path | /review-runs/f4429ea476c0.json |

The public health route reaches the Milestone 1 service. Its response does not
independently prove the image revision of every container. The provider account
must have access to the private Trello link; the screenshot preserves the result.

## Verified results

| Check | Result and evidence |
| --- | --- |
| Proposal before approval | The exact dummy title, two agenda items and meeting time were visible with Approve/Reject controls. [Proposal](staging-check-20261202/proposal.jpg) |
| Application outcome | The app reported Done and run f4429ea476c0. [Result](staging-check-20261202/completed.jpg) |
| Real Trello write | The selected test list contained one matching card with the run marker. This supports Vikram's V1 real-account/card check. [Card](staging-check-20261202/trello-card.jpg) |
| Real Calendar write | The matching event was visible on Darsh's Calendar at the approved time. [Event](staging-check-20261202/calendar-event.jpg) |
| Agenda read-back | The signed-in document route returned the two dummy items, matching times, card/event IDs and run ID. [Read-back](staging-check-20261202/agenda-read.jpg) |
| Signed-out access | After sign-out, the earlier agenda read returned unauthorized with Sign in to continue. The report also records chat requiring sign-in. [Protected read](staging-check-20261202/signed-out-agenda.jpg) |

Replaying a signed-out session, token refresh and revocation are covered by
[test_security.py](../tests/test_security.py) and [test_connections.py](../tests/test_connections.py).
Two accounts were checked on [December 16](#account-boundaries).

## Findings for Prateek and Vikram

These are browser-test observations. Darsh's subjective usability feedback was not
included in the supplied evidence.

1. Visiting Connections and returning with Back removed the visible proposal. This
   does not prove the stored proposal was deleted.
2. The Done result lacked card/event/agenda links and separate artifact outcomes.
   Agenda verification required a documented API read and code knowledge beyond
   the getting-started guide. The result screenshot preserves the missing links.
3. Repeating the completed chat request asked for approval but offered no new
   approval button. This is a conversation-state finding, not evidence that the
   backend duplicated an object or that backend replay passed.
4. The guide assumes an existing Trello board/list. A private test board and list
   were created, with Darsh's authorization, because the account had no open board.
5. The report also records literal Markdown in prose, a generic working message
   during approval, and ambiguous date-only Calendar expiry wording. Grant lifetime
   was not measured, so no expiry defect is claimed.

What changed after this run: [#189](https://github.com/FaizalJnu/OSPSD-TEAM-6/pull/189) (December 3) fixed findings
1, 2 and 4. The chat reloads the conversation and its proposal, Done links the
Trello card, the calendar day and the agenda, and the guide explains making a Trello
board and list. For finding 3, #189 tells the user when nothing is waiting for
approval, and [#230](https://github.com/FaizalJnu/OSPSD-TEAM-6/pull/230) makes the agent show the review card instead of
asking in chat. In finding 5, [#224](https://github.com/FaizalJnu/OSPSD-TEAM-6/pull/224) renders the Markdown, the
Calendar expiry date is gone from Connections ([#275](https://github.com/FaizalJnu/OSPSD-TEAM-6/issues/275)), and the
working message during approval was kept.

## Cleanup

| Artifact | Recorded state |
| --- | --- |
| Test Calendar event | Removed through Calendar UI; exact-title search returned no results. Trash was not emptied. [Search](staging-check-20261202/calendar-event-removed.jpg) |
| Test Trello card/list | Reported archived, rather than permanently deleted. |
| Test board Jd3fWeuY | Closed and recoverable. [Closed board](staging-check-20261202/trello-board-closed.jpg) |
| Agenda and run record | Retained after the December 2 test. On December 16, Debasmith reported that S3 was empty when asked about this run. See the [December 16 cleanup](#december-16-cleanup). |
| Application records | Retained. Apply the project's audit-retention procedure; no broad deletion is requested. |
| Provider connections | Still connected after application sign-out. The archived destination was replaced with an active test list before the December 16 writes. |

Only the uniquely named test Calendar event was edited/deleted by this test. The
report did not inventory other events before and after, so it is not a general
audit of all Calendar changes.

## Where the other checks are

The December 2 run used one account and supplied its own agenda text.

- Two accounts, replay, disconnecting and reconnecting, calendar conflicts and busy
  messages: the [December 16 checks](#december-16-staging-checks).
- Preparing a meeting from open issues and upcoming events: the [evaluation](EVALUATION.md),
  with the real model and fake providers.
- Restart, expired and revoked access, and limits: the automated tests in the
  [security table](READINESS.md#d5-security-evidence).
- Outside testers' complete journeys: [F4](READINESS.md#follow-up-work-and-decisions).
- Time to the first progress indication and to the reply:
  [five timed requests](READINESS.md#progress-and-duration-on-staging-f12).

Credentials, session tokens and OAuth codes stay out of the evidence.

## December 16 staging checks

Two internal accounts used separate browser profiles, real Google Calendar and
Trello connections, and different active lists on private test boards. The user
handled sign-in and consent. Browser automation used dummy content and checked
the results. The evidence for A includes screenshots and rendered text. B's
results come from timed browser reports. Account details and captures stay
private. All times below are December 16, 2026, New York time.

Staging `/health` reported [2445cf3](https://github.com/FaizalJnu/OSPSD-TEAM-6/actions/runs/49690971123)
at 13:17 and 13:54, then [d9235e1](https://github.com/FaizalJnu/OSPSD-TEAM-6/actions/runs/49880905624)
at 14:18. Both deployments passed the smoke check. The health route identifies
the m1 service. The later interface also displayed the new wait message from
[#307](https://github.com/FaizalJnu/OSPSD-TEAM-6/pull/307).

### Approval and replay

On the first build, changing A's draft removed the previous approval button.
Rejecting the replacement at 13:38 left no matching Calendar event. The two
approved tests used separate proposals.

| Account | Approval | Result |
| --- | --- | --- |
| A | Approved once, then at 13:47:26 approved the **same proposal** from an untouched second tab. | By 13:47:49 the repeated approval returned the same run and links. The matching card and event counts went from zero before approval to one each after replay. A opened the saved agenda. |
| B | Approved once between 13:50 and 13:55. | One matching card, one event and a readable agenda. No replay on B. |

The prompts supplied dummy agenda items, so this check is about approval and replay.
Both accounts were internal.

### Account boundaries

| Time | What the browser showed |
| --- | --- |
| 13:31 to 13:55 | A could open the December 2 agenda and its new agenda. B could open its own agenda and was refused both of A's. A was refused B's agenda at 13:54:56 and opened its own a second later. No refusal showed the other agenda's title or body. |
| 13:55 to 13:58 | After sign-out, both accounts had to sign in to read their own agendas. Home, Chat, Jobs, Connections, Agendas and Usage withheld private content in A's signed-out session. |
| 14:01 to 14:02 | A showed both providers disconnected while B still showed both connected. Each account could read its own stored agenda after disconnecting both providers. Both later showed their own connections and selected lists after consent. |
| 14:17:54 to 14:17:55 | After reconnecting, A was refused B's agenda and opened its own. |
| 14:22 to 14:26 | B showed both connections, then Agendas and Chat asked for sign-in without a deliberate logout. A fresh browser check also opened signed out. The cause is unknown. This interrupted B's repeat check. |

These are visible results from the browser. The automated tests cover HTTP statuses
and other users' conversations, proposals, jobs and connections.
[The security table](READINESS.md#d5-security-evidence) separates the two.

### API routes without a valid session

At 17:30 ET, with staging at `7150d4a`, we sent a request to each of the user API's 17
protected routes without a valid session.

| Session sent | Result |
| --- | --- |
| None | 401 on all 17 |
| Malformed | 401 on all 17 |
| Well-formed, but never issued | 401 on all 17 |

### Past dates and calendar conflicts

Faizal repeated the two requests from [#275](https://github.com/FaizalJnu/OSPSD-TEAM-6/issues/275), signed in with a real calendar.

| Request | Result |
| --- | --- |
| A review yesterday at 3 PM | The agent said first that the time had passed, then asked for another. |
| A review at 3 PM, when the calendar already had an event | Before [#312](https://github.com/FaizalJnu/OSPSD-TEAM-6/pull/312): the proposal came without a warning, because the agent ran out of tokens before its reply. After it: the agent warned about the event already at that time. |

### Busy message before and after PR 307

With dummy context set, A sent the request from
[#255](https://github.com/FaizalJnu/OSPSD-TEAM-6/issues/255),
“Prepare Friday's sprint review at 3 pm from our open issues.” A then supplied a title.

- At 13:42:37 on `2445cf3`, the title change showed a 39-second wait. After
  118 seconds the draft was still waiting. A manual resend updated the proposal.
- On `d9235e1`, one send at 14:20:38 produced the proposal by 14:21:23. One
  title update at 14:21:39 replaced it by 14:22:30. Each message appeared once,
  with one current approval button and no busy warning or manual resend.
- A rejected the result at 14:23. No matching event, active test card or new
  saved agenda appeared.

The second attempt verifies the visible outcome for this conversation. There
was no request trace to confirm a 429 or internal retry. A separate
[local test](https://github.com/FaizalJnu/OSPSD-TEAM-6/pull/307) with a simulated
clock recorded a 429, a 53-second wait and success with one pending proposal.
The change keeps the existing quota.

### December 16 cleanup

Both test cards were archived and the matching Calendar events were deleted.
Exact-title searches found no remaining events. Trash was left intact. Both
private boards and lists remain active. The new agendas and application records
were retained. A still showed both connections at 14:23. B last showed both connected
before the sign-in prompt. No final disconnect was recorded.

At 13:31:41 ET, A opened the December 2 agenda for `f4429ea476c0`. At 14:51 ET,
Debasmith reported that S3 was empty in response to a request about this run.
His update did not list the paths he checked. Teardown deletes anything left. The [load-test cleanup](LOAD_TEST.md#provider-writes-not-cleaned-up)
covers a different run.

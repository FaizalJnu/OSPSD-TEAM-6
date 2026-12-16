# Staging verification, December 2, 2026

Account owner: Darsh Shani, Team 6. Main provider checks took place at approximately
19:32 to 19:42 America/New_York on December 2 (December 3 UTC). Authentication
handoff time was not measured. This interval is not a task-latency measurement.

Darsh completed sign-in and Google/Trello consent. Browser automation inspected
and approved the dummy proposal, checked the provider objects and read the agenda.
The supplied report and screenshots were reviewed for this record. This establishes
functional verification with one internal account; a guide-only human usability run
and an outside-user check are not established by these artifacts.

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

This was not an independently retained old-token replay test. Consent scopes,
refresh/revoke/reconnect and two-account isolation were not inspected in this run.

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
| Agenda and run record | Retained. Removing exactly these test paths, under Darsh's user prefix, is [future work F8](READINESS.md#future-work). |
| Application records | Retained. Apply the project's audit-retention procedure; no broad deletion is requested. |
| Provider connections | Still connected after application sign-out. The saved Trello destination is archived and must be changed before another creation test. |

Only the uniquely named test Calendar event was edited/deleted by this test. The
report did not inventory other events before and after, so it is not a general
audit of all Calendar changes.

## Live checks outside this run

Each is listed with an owner, a due date and an issue under [future work](READINESS.md#future-work)
in the readiness record.

- Context reading (F4): the request supplied dummy agenda text and asked to avoid
  existing personal content. No model/tool trace was inspected, so this run does
  not show the agenda being derived from open issues and Calendar context.
- Replay (F4): repeat the approved backend operation and verify unchanged provider
  counts; repeating chat text alone does not exercise that guarantee.
- D5 (F2 and F3): two-account ID substitution, old-session replay after sign-out,
  restart persistence, provider refresh/revoke/reconnect and live limits. Use
  supported public interface routes and an authorized internal harness; a proxy 404
  for the internal-only agent is not an isolation result.
- D8 (F4): an outside user follows the guide, returns later and disconnects a provider.
- Release: bucket isolation is restriction 4 (F1); the team's launch decision is
  recorded in [READINESS.md](READINESS.md).

Further context-reading tests need controlled accounts and dummy provider content.
Preserve the earlier restriction on existing personal Calendar items. Credentials,
session tokens and OAuth codes must stay out of the evidence.

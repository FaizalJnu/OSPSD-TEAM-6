# Meeting Prep: launch-week traction

Owner: Darsh Shani. Updated December 8, 2026. **All-account staging cohort report.**

The [brief](BRIEF.md#success-metrics) defines the targets. The launch announcement
pointed to staging, so this report uses staging and keeps production separate.

## Source and measurement window

Debasmith supplied the results in
[PR #243](https://github.com/FaizalJnu/OSPSD-TEAM-6/pull/243), extracted on
**December 7 at 20:40 America/New_York**. The
[query revision 323e358](https://github.com/FaizalJnu/OSPSD-TEAM-6/blob/323e3585cf40771e7f2a04fc8532d7df194aad3e/product/sql/launch_week.sql)
is submitted in that open PR. Its source was inspected; the database was not
independently queried for this report.

The window is **December 2, 00:00 inclusive to December 7, 00:00 exclusive,
America/New_York** (December 2, 05:00 to December 7, 05:00 UTC). Everyone is counted,
including teammates and test accounts. Days and calendar weeks use New York time.

- Users and requests come from agent runs started in the window.
- Scenario 1 includes conversations created in the window that reached a proposal.
  Conversations that never reached a proposal are outside that denominator.
- Approval and outcome timestamps are not capped at the end of the window.
  Conversation outcomes and the approval-time sample reflect the extraction time.
  This is a cohort report, not a frozen December 6 closing-state measurement.

## Reported staging results

| Measure | Result |
| --- | --- |
| Active users | 7 |
| Returning users, active on at least two New York dates | 2 |
| Requests, meaning agent runs | 30 |
| Requests ending in an approved change | 7 of 30, 23.3% |
| Scenario-1 conversations with a proposal | 9 |
| Completed / failed after approval / abandoned / in progress | 7 / 0 / 2 / 0 |
| Users with two completed reviews in one calendar week | 1 |
| Median first message to approval | 2 minutes 12 seconds, sample of 7 approved conversations |

Completed means approval was stored and all proposed actions have succeeded
outcomes. The agent's only permitted write is the fixed review-meeting workflow,
which creates the Trello card, Calendar event and agenda. These counts describe
saved execution outcomes, not a fresh check that each provider object still exists.

## Comparison with the brief

| Brief metric | Target | Reported result | Assessment |
| --- | --- | --- | --- |
| Scenario-1 conversations ending in an approved, successful proposal | At least 60% | 7 of 9, 77.8% | Above target for the reported cohort; the outcome-cutoff limitation above applies. |
| Median first-message-to-approval time | At most 3 minutes | 2 minutes 12 seconds, n=7 | Below the threshold for the reported approval sample. |
| Users preparing a second review in the same week | At least 3 | 1 | Below target. Approval weeks are measured at extraction, including any later approvals. |
| Scenario-2 questions answered with a complete reply and no tool error | At least 80% | Not measured by this query | No measured result available. |

The request approval share, 23.3%, uses 30 agent runs. It is different from the
77.8% completion rate among nine proposed conversations. Neither is an
outside-user-only conversion rate.

## What remains unknown

The team-excluded and final-window production extracts have not been supplied in
the repository evidence. Production's older December 5 snapshot of one user and
zero runs is not used as a final launch-week count. No staging/production totals
are combined, and the seven active accounts are not described as seven outsiders.

The sample shows completed use, but repeat use fell short of the brief's target.
It does not establish adoption among outside project leads. The confirmed storage
exposure in [POSTMORTEM.md](POSTMORTEM.md) also means completion counts cannot stand
in for the brief's safety guardrails.

## Remaining reporting work

- Debasmith: supply the team-excluded and production outputs, and confirm whether
  the reported completions occurred before the window closed or afterward.
- Faizal: review the query in #243.
- Vikram: supply scenario-2 usage evidence or retain the explicit unmeasured result.
- Darsh: incorporate those results and close [#202](https://github.com/FaizalJnu/OSPSD-TEAM-6/issues/202)
  when its remaining reporting criteria are met.

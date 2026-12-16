# Meeting Prep: launch-week traction

Owner: Darsh Shani. Updated December 16, 2026.
**Primary results exclude team and TA accounts, using the owner's private filter.**

The [brief](BRIEF.md#success-metrics) defines the targets. The
[launch post, December 3](https://nyu-cwf8604.slack.com/archives/C0C13TUUZJ5/p1796303391246719)
sent testers to staging. Staging and production are reported separately.

## Source and measurement window

Debasmith supplied the aggregates in his December 8 team message, with the
all-account results also recorded in merged
[PR #243](https://github.com/FaizalJnu/OSPSD-TEAM-6/pull/243).
The [query revision 323e358](https://github.com/FaizalJnu/OSPSD-TEAM-6/blob/323e3585cf40771e7f2a04fc8532d7df194aad3e/product/sql/launch_week.sql)
uses the same definitions as B9. The query source was inspected; the database
queries and private exclusion list were not independently audited for this report.
No account email addresses are included here.

The window is **December 2, 00:00 inclusive to December 7, 00:00 exclusive,
America/New_York** (December 2, 05:00 to December 7, 05:00 UTC). Days and calendar
weeks use New York time. Reported extraction times are listed with each cohort.

- Users and requests come from agent runs started in the window.
- Scenario 1 includes conversations created in the window that reached a proposal.
  Conversations that never reached a proposal are outside that denominator.
- Approval and outcome timestamps are not capped at the window end. Outcomes are
  measured at extraction, so later completions may be included. This is a cohort
  report, not a frozen December 6 closing-state measurement.

## Reported results

| Measure | Staging: team/TA excluded | Staging: all accounts | Production: team/TA excluded |
| --- | --- | --- | --- |
| Extracted, as reported | Dec 8, 01:21 | Dec 7, 20:40 | Dec 8, 01:20 |
| Active accounts | 2 | 7 | 0 |
| Returning accounts, active on at least two New York dates | 0 | 2 | 0 |
| Requests, meaning agent runs | 5 | 30 | 0 |
| Requests ending in an approved change | 1 of 5, 20% | 7 of 30, 23.3% | 0; no percentage denominator |
| Scenario-1 conversations with a proposal | 2 | 9 | 0 |
| Completed / abandoned | 1 / 1 | 7 / 2 | 0 / 0 |
| Users with two completed reviews in one calendar week | 0 | 1 | 0 |
| Median first message to approval | 6 minutes 33 seconds, n=1 | 2 minutes 12 seconds, n=7 | No approval sample, n=0 |

The all-account extract also reports zero failed-after-approval and zero
in-progress scenario-1 conversations. The production report says all counts are
zero; its median is undefined, rather than a zero-second approval time.

Completed means approval was stored and every proposed action has a succeeded
outcome. The only permitted agent write is the fixed workflow creating the Trello
card, Calendar event and agenda. These are saved execution outcomes, not fresh
checks that the provider objects still exist. Accounts are not necessarily unique
people, and the private filter is described only as team/TA-excluded.

## Comparison with the brief

The primary comparison uses the **team/TA-excluded staging cohort**.

| Brief metric | Target | Filtered result | Assessment |
| --- | --- | --- | --- |
| Scenario-1 conversations ending in an approved, successful proposal | At least 60% | 1 of 2, 50% | Below target for the reported cohort. |
| Median first-message-to-approval time | At most 3 minutes | 6 minutes 33 seconds, n=1 | Above the target time; only one approval was measured. |
| Users preparing a second review in the same week | At least 3 | 0 | Below target. |
| Scenario-2 questions answered with a complete reply and no tool error | At least 80% | No launch-week figure: the published totals do not identify these questions | In our [evaluation](EVALUATION.md#running-in-the-background-207) with test data, all 3 runs named the right review and date. |

The 20% request approval share uses five agent runs. The 50% completion rate uses
two proposed conversations. The all-account completion rate is 7/9, or 77.8%, but
that includes internal accounts and is not the primary outside-team result.

### Scenario 2 measurement

The [companion query](../sql/launch_week_scenario_2.sql) uses the same dates and
private team and TA exclusions as the launch-week report. The operator labels
each run by the original question. Asking about an existing review counts even
if a tool failed. A request to prepare a new review is a different task.

The query checks the original sample size (five runs, two accounts), requires
a label for each run and checks for ambiguous message matches. A success needs
a completed turn, a nonblank final reply, no run or tool error and no proposal.
This measures reply delivery. It cannot tell whether the reply was accurate.

Report only the two counts and extraction time when the status is `ready`.
Zero questions gives no percentage. This report gives no scenario 2 figure, because the
runs were not labelled.

## Comparison with evaluation and tester feedback

The pre-launch [V3 evaluation](EVALUATION.md#results-v3) passed 5/5 scenario-1 runs
using the real model and fake providers. The filtered launch cohort completed 1/2
proposed conversations with real users and providers. The task setup, prompt
versions and denominators differ, so this is not a measured drop from 100% to 50%.
It shows why the controlled sample could not establish live completion or adoption.

Three pieces of direct launch feedback explain changes we made:

- The [#215 reviewer](https://github.com/FaizalJnu/OSPSD-TEAM-6/issues/215) wrote,
  "It was unclear whether another reply would show the review card or create
  records." #230 made the approval step clearer.
- The [#217 reviewer](https://github.com/FaizalJnu/OSPSD-TEAM-6/issues/217) wrote,
  "After revision, I inferred that the bottommost proposal was current." #224
  labels the current and superseded proposals.
- The [#219 reviewer](https://github.com/FaizalJnu/OSPSD-TEAM-6/issues/219) wrote,
  "The Calendar link opened my default personal google account." #231 added a
  connected-account hint and clearer result presentation.

These reports establish usability problems in those journeys. They do not show
why the abandoned conversation stopped or how much each fix improved completion.

## Interpretation and limits

The filtered sample shows one completed workflow and no returning accounts. It
does not meet the three measured scenario-1 targets, and is too small to establish
repeat adoption among outside project leads. Production has no measured activity
in the filtered launch-window extract; its counts are not added to staging.

The post-week extraction and unbounded approval/outcome timestamps remain limits
of the query. The report has no scenario-2 or time-at-cutoff figure.
Completion counts also do not establish the brief's safety guardrails: the storage
exposure and the access checks are recorded in [POSTMORTEM.md](POSTMORTEM.md)
and [READINESS.md](READINESS.md).

The merged usage page (#238) counts days in UTC; this report counts days in New
York time. Its live totals should not be substituted for this fixed-window report.

# Meeting Prep: launch-week traction

Owner: Darsh Shani. Updated December 6, 2026. **December 5 data snapshot.**

The [brief](BRIEF.md#success-metrics) sets the targets for December 2 to 6.
The launch announcement pointed to staging, so its usage is reported here.
Production at https://dsm.packapunch.xyz is kept separate.

## Evidence and counting

Debasmith supplied the December 5 aggregate results in
[B9 PR #197](https://github.com/FaizalJnu/OSPSD-TEAM-6/pull/197).
The [SQL at revision 3cc8a45](https://github.com/FaizalJnu/OSPSD-TEAM-6/blob/3cc8a4556d8bccfc9e38c8b4739a7e28605aa09e/product/sql/usage.sql)
defines the counts. The query source was inspected; the database queries were not
independently rerun for this report. B9 and this preliminary report are merged
through #197 and #203. The recorded counts remain the December 5 snapshot.

The queries include teammates and test accounts and have no date filter. These
results describe the available staging data when the owner ran them, not a final
Dec 2 to 6 cohort or a count of outside users. The exact extraction time and
database timezone were not supplied. Retention or cleanup can also change later
counts.

## Staging snapshot

| Measure | Reported result | Definition |
| --- | --- | --- |
| Active users | 2 | Users with at least one agent run |
| Requests | 5 | Agent runs, not conversations or unique people |
| Scenario-1 conversations | 1 completed, 1 abandoned | Conversations with a proposal; completed means approved with all proposed actions succeeded; abandoned means no approval and no activity for 30 minutes |
| Requests ending in approved changes | 1 of 5, 20% | Agent runs linked to an approved proposal; this is not the scenario-1 completion rate |
| Returning users | 1 | Active on at least two distinct database dates |
| Users completing two reviews in a week | 0 | Two distinct completed conversations in the same database calendar week |
| Median first-message-to-approval time | 1 minute 5 seconds | Approved conversations; sample size was not supplied |

The production snapshot in the same PR reports 1 user and 0 runs. These counts
are separate from staging and do not establish additional product adoption.

## Comparison with the brief

| Brief metric | Target | Current evidence and limit |
| --- | --- | --- |
| Scenario-1 conversations ending in an approved proposal with all three changes successful | At least 60% | B9 reports 1 completed of 2 proposed conversations, or 50%. This provisional ratio is below target. Confirm the launch window and that each counted proposal contains all three required actions before treating it as the final metric. |
| Median first-message-to-approval time | At most 3 minutes | Reported 1 minute 5 seconds is below the threshold, but the approved-conversation sample size and launch window are missing. This does not establish performance for new users. |
| Users preparing a second review in the same week | At least 3 | Reported 0. The snapshot does not show the target met; rerun for the agreed launch window. |
| Scenario-2 questions answered with a complete reply and no tool error | At least 80% | Not measured by these five queries. Requires a scenario-specific count and denominator. |

Two active accounts and one completed review are too little evidence to claim
traction among outside project leads. B9 also does not measure the brief's five
zero-tolerance safety guardrails. Security and replay evidence stays in
[READINESS.md](READINESS.md); missing evidence is not a zero-incident count.

## To finalize after launch week

- Debasmith: provide aggregate outputs for Dec 2 to 6 with exact bounds, timezone,
  account inclusion, query revision and sample sizes. Use staging for the launch
  audience and keep production results separate.
- Darsh and Vikram: agree the scenario-1 denominator, verify the required three
  actions, and obtain scenario-2 results or record that they were not measured.
- Darsh: replace this snapshot with the final comparison and its limitations.
- Vikram: correct the launch link to production. Do not combine the two databases
  or treat the correction as evidence of a new user completing the product.

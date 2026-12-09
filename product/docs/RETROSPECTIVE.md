# Meeting Prep retrospective

Editor: Darsh Shani. Updated December 8, 2026. Draft for Milestone 3.
Other owners' personal reflections and the team's release decision remain open.

## What we delivered

[v0.3.0](https://github.com/FaizalJnu/OSPSD-TEAM-6/releases/tag/v0.3.0)
released the signed-in meeting-prep product. Users connect their own Trello and
Calendar, review a proposal, and approve the card, event and agenda together.
Subsequent dev work added background jobs, a home page and theme, clearer proposal
state, formatted replies, local agenda times and account-aware result links.
Those changes are not described as part of the earlier production release.

External feedback drove the changes in #224, #230 and #231, described below.
Darsh's completed Course Autopilot review, including cleanup and limits, is in
[Team 3 issue #182](https://github.com/Shreyas191/OSPSD-Team-3/issues/182).

## What the results say

The [traction report](TRACTION.md) records two active staging accounts and five
requests after excluding team and TA accounts. One of two proposed conversations
completed: 50%, below the 60% target. Time to approval was 6:33, above the
three-minute target, with only one approval measured. No filtered user completed
two reviews; the target was three users. All three measured scenario-1 targets
were missed in this small sample. Scenario 2 remains unmeasured.

The all-account figures remain separate: seven active accounts, 30 requests,
7/9 completed proposed conversations and a 2:12 median across seven approvals.
Production's filtered counts are zero. The report records the extraction times,
private-filter attribution and the query's outcome-cutoff limitation.

## Which assumptions in our brief were right, and which were wrong?

The [brief](BRIEF.md#assumptions-and-risks) listed seven assumptions. Discovery
supported the problem of collecting scattered status, but not our choice of tools.

| Brief assumption | What the evidence supports |
| --- | --- |
| 1. Leads prefer approval before actions | Mixed. Shini and Shreyas wanted to check shared changes first ([discovery](DISCOVERY.md)). Dayana said, "I think we would want it done and then reviewed." Preferences do not establish adoption. |
| 2. Users can connect their own provider accounts | Demonstrated in the tested journeys: [#219](https://github.com/FaizalJnu/OSPSD-TEAM-6/issues/219) records a real card, event and agenda. Refresh, revocation and isolation need separate checks. |
| 3. Our users already use Trello and Google Calendar | Not supported by the two merged discovery conversations. Both teams use GitHub; Shini's team schedules in WhatsApp. Our integrations do not fit their existing workflow. |
| 4. Retries never create duplicates | Passes controlled tests. The #219 reviewer saw no duplicates in one completed workflow, but did not report a forced-failure replay. The remaining live resume check is still a gate in [readiness](READINESS.md). |
| 5. Groq's free tier is enough | About one full turn per minute across users and jobs proved restrictive. #242 makes limits configurable without raising the provider quota. A run also exceeded the intended 6,000-token cap ([#247](https://github.com/FaizalJnu/OSPSD-TEAM-6/issues/247)). |
| 6. The model reads dates and times correctly | Mixed. The #219 meeting landed at the requested time, but [#228](https://github.com/FaizalJnu/OSPSD-TEAM-6/issues/228) found a correct date described with the wrong weekday. #232 added a code check; the current-prompt remeasurement remains in [#245](https://github.com/FaizalJnu/OSPSD-TEAM-6/issues/245). |
| 7. Users reconnect Calendar weekly | Still unverified as a usable arrangement. We have no observed expired-grant/reconnect journey. Closing #183 does not establish the current Google console mode or grant lifetime. |

Dayana's December 6 written reply was supplied by Prateek on December 8. None of
these discovery replies was an observed workflow or permission to skip approval.

A more serious assumption sat underneath the brief's isolation guardrail: that
per-user prefixes were enough to keep stored files private. The signed-in API kept
users apart, but a public storage service could read the same bucket. Stopping its
containers did not survive redeployment. The [blameless postmortem](POSTMORTEM.md)
records the exposure, containment and follow-ups. Incomplete logs cannot rule out
earlier outside access. Private storage and the access checks remain pending.

## What did users do that we did not expect?

- **They had to ask for the approval controls.** In
  [#215](https://github.com/FaizalJnu/OSPSD-TEAM-6/issues/215), the agent asked whether
  to "submit this proposal" without showing buttons. Only an explicit request for
  a reviewable card produced them. #230 made the next step clearer.
- **They revised the meeting before approving.** The
  [#217](https://github.com/FaizalJnu/OSPSD-TEAM-6/issues/217) reviewer moved it from
  3 PM to 4 PM, then inferred which proposal was current from its position. #224
  labels the current card and removes controls from superseded ones.
- **They opened results with another Google account selected.** The #219 reviewer
  found the event only after switching accounts. #231 added a connected-account
  hint, local times, board names and clearer result links. A successful provider
  write alone had not made the result easy to find.
- **They wanted their test data removed.** A Team 5 tester's deletion request needed
  manual bucket access and led to the storage check in the postmortem. We had built
  creation and approval without a deletion control in the app.

We kept one approval for the card, event and agenda together. We also kept the
Trello creation marker: removing it would break retry lookup. Meeting details in
that description need a partner-package change, requested in
[Team 4 #187](https://github.com/Tyler-Arciniaga/OSPSD-Team-4/issues/187).
The planted-issue finding in
[#246](https://github.com/FaizalJnu/OSPSD-TEAM-6/issues/246) is still open; clearer
presentation does not resolve unsafe proposal content.

## What would we change about how we planned the work?

- **Check the audience first.** Discovery came after the build. Learn where people
  keep work before choosing integrations. If the course fixes the providers,
  recruit people who already use them.
- **Make launch gates apply to every public environment.** The December 3 launch
  post sent testers to staging while production was being prepared. A gate written
  as "before outside-user launch" did not protect that change of plan. Check the
  condition on both origins, including public storage paths and a redeploy after
  containment. Share operations ownership and schedule restore, rollback and alert
  evidence during the build.
- **Collect evidence as changes land.** Open integration PRs earlier, keep their
  bases current and record the tested revision. Distinguish local tests, live
  journeys and failure drills in [readiness](READINESS.md).
- **Pilot repeat use and shared capacity earlier.** The filtered sample has no
  returning accounts. It does not tell us why one proposal was abandoned. Test a
  second real review and overlapping users before calling the workflow convenient;
  measure the shared budget as well as an isolated model call.

## Darsh's contribution

My work covered sign-in and sessions, per-user connections, security checks,
readiness and release records. I also collected Shini's discovery answers and
completed the Team 3 product review. The connection-hint fix (#241) and budget
configuration (#242) are tested and merged into dev; their live follow-up evidence
is still needed.

## Inputs still needed

| Owner | Remaining contribution |
| --- | --- |
| Faizal | Team launch decision, release scope and reflection on reviews/integration |
| Debasmith | Remaining isolation and operations evidence, and reflection on deployment/containment |
| Vikram | Evaluation follow-ups #245, #246 and #247, demo story, and reflection on the agent/game day |
| Prateek | Usage-page #238 staging comparison, remaining interface evidence, and reflection on usability changes |

## Evidence and release

See the [design](DESIGN.md), [readiness record](READINESS.md),
[evaluation](EVALUATION.md), [load test](LOAD_TEST.md), [game day](GAME_DAY.md) and
public [project board](https://github.com/users/FaizalJnu/projects/1).
The [postmortem](POSTMORTEM.md) is merged. Background-job evidence and its limits
are in evaluation; the merged usage page still needs its live query comparison.
A signed-in deployment gate and deliberately broken release blocking promotion
are not established. [#249](https://github.com/FaizalJnu/OSPSD-TEAM-6/issues/249)
tracks the launch decision, remaining fixes and final release. The dev-to-main
release uses Create a merge commit.

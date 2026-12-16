# Meeting Prep retrospective

Editor: Darsh Shani. Updated December 16, 2026, for Milestone 3 and release v0.5.0.
The team's launch decision, ready with restrictions, is in [READINESS.md](READINESS.md).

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
were missed in this small sample. The report has no scenario 2 figure, because the
launch-week totals do not identify those questions.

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
| 2. Users can connect their own provider accounts | Demonstrated in the tested journeys: [#219](https://github.com/FaizalJnu/OSPSD-TEAM-6/issues/219) and [#275](https://github.com/FaizalJnu/OSPSD-TEAM-6/issues/275) record a real card, event and agenda. On December 16 two staging accounts connected, disconnected and reconnected both providers, and neither could open the other's agendas ([checks](STAGING_CHECK.md#account-boundaries)). |
| 3. Our users already use Trello and Google Calendar | Not supported by the three merged discovery conversations, from two teams. Both teams use GitHub; Shini's team schedules in WhatsApp, and Dayana, on the same team, said it had no dedicated workspace for tasks or meeting invites. Our integrations do not fit their existing workflow. |
| 4. Retries never create duplicates | Passes controlled tests. The #219 reviewer saw no duplicates in one completed workflow, but did not report a forced-failure replay. On December 16, repeating an approval on staging created nothing new ([replay](STAGING_CHECK.md#approval-and-replay)). |
| 5. Groq's free tier is enough | About one full turn per minute across users and jobs proved restrictive. #242 makes limits configurable without raising the provider quota. A run also exceeded the intended 6,000-token cap ([#247](https://github.com/FaizalJnu/OSPSD-TEAM-6/issues/247)). |
| 6. The model reads dates and times correctly | Mixed. #228 found a wrong weekday beside a correct date; #232 added a code check. The small remeasurement in [#262](https://github.com/FaizalJnu/OSPSD-TEAM-6/pull/262) found correct weekdays wherever supplied, but one of five next-review replies asked for meeting details instead of answering. |
| 7. Users reconnect Calendar weekly | No longer the arrangement. The Google app was published on December 3 (Observed by Faizal in the Google Cloud console; recorded in [#272](https://github.com/FaizalJnu/OSPSD-TEAM-6/pull/272)), so refresh tokens issued after that no longer expire after 7 days. A grant made while the app was in testing mode can still expire, and we have no observed expired-grant/reconnect journey. Until verification, Google shows an unverified-app warning and caps the Calendar scope at 100 users. |

Dayana's December 6 written reply was supplied by Prateek on December 8. None of
these discovery replies was an observed workflow or permission to skip approval.

A more serious assumption sat underneath the brief's isolation guardrail: that
per-user prefixes were enough to keep stored files private. The signed-in API kept
users apart, but a public storage service could read the same bucket. Stopping its
containers did not survive redeployment. The [blameless postmortem](POSTMORTEM.md)
records the exposure, containment and follow-ups. Incomplete logs cannot rule out
earlier outside access. The public service stays off until teardown. We closed separate
private storage as not planned on December 16 ([F1](READINESS.md#follow-up-work-and-decisions)).

December 9 exposed a second boundary failure: **Prepare by hand** accepted
signed-out submissions and used the team's provider credentials. Team 1's card
landed on the team's board, even though the agent used the person's connections.
[#259](https://github.com/FaizalJnu/OSPSD-TEAM-6/pull/259) removes that form from
`dev`, and v0.4.0 removed it from production on December 9. Signed out, both routes
returned 404 there on December 16. The
board being private does not prevent writes to the wrong account. We must check
every entry point, including older pages, against identity and approval rules.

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
[#263](https://github.com/FaizalJnu/OSPSD-TEAM-6/pull/263) now quotes agenda text and
flags suspicious items. The warning is heuristic; it does not prove all hostile
content is detected. The brief's decision, recorded in #262, keeps approval for
every write.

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
configuration (#242) are tested and merged into dev.

## Vikram's reflection

Supplied December 9:

- **Shipped:** home page and dark theme (#218), cache busting (#221), game day and
  runbook (#223), agent reply fixes (#232, #233, #234), and the background-jobs
  evaluation (#236).
- **Went wrong:** browsers kept old CSS after the redesign until #221. Background
  jobs failed until `JOB_GRANT_KEY` was set. Evaluation found the token overrun
  (#247) and planted issue titles shown as ordinary agenda items (#246).
- **Next time:** evaluate the agent before launch and make deployment fail when a
  required key is missing.

## Prateek's reflection

Supplied December 9:

- **Shipped:** the web interface: sign-in, Calendar/Trello Connections with a list
  picker, chat and approval screens, the getting-started guide, interface smoke
  and security tests, and the Usage page for traction.
- **Went wrong:** real users found lost chat, missing result links and approval
  prompts without buttons. #189 addressed the interface gaps after launch week
  had already started; the agent's proposal-card fix followed in #230.
- **Next time:** have someone outside the team use staging a week earlier, and
  release each fix to production promptly so production does not lag dev.

## Faizal's reflection

Supplied December 9:

- **Shipped:** the product scope, the plan of work and reviews of the team's pull
  requests. The design document in the repository (#139), stored provider
  connections and per-user Trello (#136), and the privacy policy for the Google
  sign-in app (#184), which is now published (#272). The fixes for launch feedback
  #215, #217 and #219 (#224, #230, #231), and the removal of Prepare by hand
  (#259). Leon Liu's discovery conversation (#253), five feedback issues for Team 2
  ([#123](https://github.com/Airbus-A330/OSPSD-Team-2/issues/123) to
  [#127](https://github.com/Airbus-A330/OSPSD-Team-2/issues/127)) and the request
  for card details in [Team 4 #187](https://github.com/Tyler-Arciniaga/OSPSD-Team-4/issues/187).
- **Went wrong:** when I stopped maintaining Milestone 1's fixed demo on December 2,
  I left its form in the interface. It kept the team's accounts reachable without
  sign-in until Team 1 found it on December 9
  ([#260](https://github.com/FaizalJnu/OSPSD-TEAM-6/issues/260)). The product kept
  using the class storage service's bucket on my cloud account, and the move to a
  private bucket never happened ([postmortem](POSTMORTEM.md)). When I reassigned
  work on November 30, deployment, operations and telemetry stayed with Debasmith
  alone, so the restore drill only happened on December 9.
- **Next time:** when retiring a feature, remove its pages, routes and credentials
  in the same change, and list every public route with its sign-in rule before
  launch. Keep user data out of shared or public storage from the first deploy.
  Give deployment and operations a second owner from the start.

## Debasmith's reflection

Recorded December 9 by Faizal from Debasmith's merged work and his
[postmortem](POSTMORTEM.md).

- **Shipped:** deployment and infrastructure for both projects: automatic
  storage-service deploys (#123), the product deploy to production and staging with
  a smoke check and a manual deploy button (#155, #156, #157), the
  [runbook](RUNBOOK.md) (#187), a sandbox stack with run cleanup (#201), and the
  usage queries behind the [traction report](TRACTION.md) (#197, #243). As on-call
  primary he managed the hosts and stacks through launch week, ran the
  [game day](GAME_DAY.md) and the database restore drill (#265), and set up
  uptime monitoring with a public dashboard that alerts the team's Discord, then
  tested an alert firing and clearing on production (#281).
- **Went wrong (from his postmortem):** the product reused the public storage
  service's bucket, so saved agendas could be listed and downloaded without sign-in
  between December 1 and December 8. Stopping the containers did not hold, because
  the storage deploy workflow started them again, and logs lasted only as long as
  each container.
- **Next time (from the postmortem's follow-ups):** give the product its own private
  bucket and check it from outside the product; when a container is stopped on
  purpose, also stop whatever deploys it; keep logs beyond a container's lifetime.

## Follow-ups

Every owner's reflection is recorded above. The result of each follow-up is in the
[readiness record](READINESS.md#follow-up-work-and-decisions).

## Evidence and release

See the [design](DESIGN.md), [readiness record](READINESS.md),
[evaluation](EVALUATION.md), [load test](LOAD_TEST.md), [game day](GAME_DAY.md) and
public [project board](https://github.com/users/FaizalJnu/projects/1).
The [postmortem](POSTMORTEM.md), merged through
[#244](https://github.com/FaizalJnu/OSPSD-TEAM-6/pull/244), is one of the seven
extra-credit claims in the [Milestone 3 submission record](MILESTONE_3.md#extra-credit-claims).
Background-job evidence and its limits
are in evaluation.
We do not claim the deployment-gates extra credit: there is no signed-in deployment
gate, and no deliberately broken release was shown being blocked.
Version 0.4.0 was released on December 9 ([#249](https://github.com/FaizalJnu/OSPSD-TEAM-6/issues/249)), and the final
release, [v0.5.0](https://github.com/FaizalJnu/OSPSD-TEAM-6/releases/tag/v0.5.0), on December 16.

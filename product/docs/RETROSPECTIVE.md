# Meeting Prep retrospective

Editor: Darsh Shani. Updated December 8, 2026. Draft for Milestone 3.
This records the work and evidence available in the repository. The other owners'
personal reflections and the team's final release decision are still to be added.

## What we delivered

[v0.3.0](https://github.com/FaizalJnu/OSPSD-TEAM-6/releases/tag/v0.3.0)
released the signed-in meeting-prep product. Users connect their own Trello and
Calendar, review a proposal, and approve the card, event and agenda together.
Subsequent dev work added background jobs, a home page and theme, clearer proposal
state, formatted replies, local agenda times and account-aware result links.
Those changes are not described as part of the earlier production release.

External feedback drove the proposal-card and result changes in
[#224](https://github.com/FaizalJnu/OSPSD-TEAM-6/pull/224),
[#230](https://github.com/FaizalJnu/OSPSD-TEAM-6/pull/230) and
[#231](https://github.com/FaizalJnu/OSPSD-TEAM-6/pull/231).
Darsh's completed review of Team 3's Course Autopilot is recorded in
[their issue #182](https://github.com/Shreyas191/OSPSD-Team-3/issues/182).
Its provider checks, cleanup and limits are described there; the original account
evidence remains outside this repository.

## What the results say

The [traction report](TRACTION.md) now includes the owner's team/TA-excluded
extract: two active staging accounts, five requests, and one completed review out
of two proposed conversations. The completion rate is 50%, below the 60% target.
The median was 6 minutes 33 seconds across one approval, above the three-minute
target. No filtered user completed two reviews, against a target of three users.
Scenario-2 usage remains unmeasured. None of the three measured scenario-1 targets
was met in this small filtered sample.

The all-account figures remain separate: seven active accounts, 30 requests,
7/9 completed proposed conversations and a 2:12 median across seven approvals.
Production's filtered counts are zero. The report records the extraction times,
private-filter attribution and the query's outcome-cutoff limitation.

## What did not hold up

- **Storage isolation stopped at the API boundary.** Product files were reachable
  through a separate unauthenticated storage service. Stopping the containers did
  not persist when deployment restarted them. The [postmortem](POSTMORTEM.md),
  merged in #244, records the exposure, incomplete log coverage, containment and
  owned follow-ups. The private-bucket move and access check remain pending.
- **The model budget limited ordinary use.** The shared free-tier allowance admits
  about one full turn per minute. Configuration is added in merged #242; a larger
  local number alone does not increase the provider quota. Evaluation also found
  a 6,677-token run against the intended 6,000 cap, tracked in #247.
- **A proposal can still contain unwanted source text.** The planted-issue finding
  remains tracked in #246. The current-prompt remeasurement and approval decision
  are tracked in #245. Approval remains required.
- **Evidence arrived later than implementation.** Local tests, a deployed journey,
  an outside-user return visit and an operating drill answer different questions.
  The [readiness record](READINESS.md) keeps their remaining gaps visible.

## My contribution and changes I propose

My work covered sign-in and sessions, per-user connections, security checks,
readiness and release records. I also collected Shini's discovery answers and
completed the Team 3 product review. The connection-hint fix (#241) and budget
configuration (#242) are tested and merged into dev; their live follow-up evidence
is still needed.

For the next release, I'd check every public path to stored data alongside the
signed-in API. A containment change needs a redeploy check too. I'd also open
integration PRs earlier, keep their base current, and collect deployment evidence
as each change lands instead of assembling it at the deadline.

## Inputs still needed

| Owner | Remaining contribution |
| --- | --- |
| Faizal | Team launch decision, release scope and reflection on reviews/integration |
| Debasmith | Remaining isolation and operations evidence, and reflection on deployment/containment |
| Vikram | Evaluation follow-ups #245, #246 and #247, demo story, and reflection on the agent/game day |
| Prateek | Usage-page #238 staging comparison, remaining interface evidence, and reflection on usability changes |

## Milestone 3 evidence and claims

- Core product: [brief](BRIEF.md), [design](DESIGN.md), [readiness](READINESS.md),
  [evaluation](EVALUATION.md), [load test](LOAD_TEST.md) and [game day](GAME_DAY.md).
- Public project board: [OSPSD Meeting Prep App](https://github.com/users/FaizalJnu/projects/1), verified public on December 8.
- Background jobs: design/evaluation evidence exists in dev; the measured limits
  and open findings remain in EVALUATION.md.
- Blameless postmortem: POSTMORTEM.md is merged through #244 and is the evidence
  for that extra-credit claim in the Milestone 3 submission.
- Usage page: #238 is merged into dev. The staging comparison against the queries
  remains an owner follow-up; its per-day counts use UTC.
- Automated deployment-gates extra credit: a signed-in end-to-end gate and a
  deliberately broken release blocking promotion are not established here.
- Final release: [#249](https://github.com/FaizalJnu/OSPSD-TEAM-6/issues/249) tracks
  Darsh's reviewed dev-to-main merge, production smoke,
  version/tag and submission links after the readiness decision and required fixes.
  The release merge uses Create a merge commit.

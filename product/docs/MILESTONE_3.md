# Milestone 3 submission record

Team 6. Editor: Darsh Shani. Updated December 16, 2026.

The final release is [v0.5.0](https://github.com/FaizalJnu/OSPSD-TEAM-6/releases/tag/v0.5.0), December 16. Its notes name the commit and what changed.

The December 9 release is [v0.4.0](https://github.com/FaizalJnu/OSPSD-TEAM-6/releases/tag/v0.4.0) ([#249](https://github.com/FaizalJnu/OSPSD-TEAM-6/issues/249)),
released from `dev` to `main` through [#282](https://github.com/FaizalJnu/OSPSD-TEAM-6/pull/282).
The [production deployment](https://github.com/FaizalJnu/OSPSD-TEAM-6/actions/runs/48442719685)
passed at `9fd574053ceb4c0f5fce5e12ff0b5d7e77fbee53`.
On December 16 the [OCI storage tests](READINESS.md#oci-storage-verification)
passed on the same commit. All 26 generated test prefixes were empty after cleanup.
The staging checks below also cover later changes on `dev`.

## Product and evidence

- Production: https://dsm.packapunch.xyz
- Staging: https://dsm-staging.packapunch.xyz
- [Getting started](../../interface/GETTING_STARTED.md), [brief](BRIEF.md),
  [design](DESIGN.md) and [public project board](https://github.com/users/FaizalJnu/projects/1).
- [Readiness and launch decision](READINESS.md), [traction](TRACTION.md),
  [retrospective](RETROSPECTIVE.md) and [evaluation](EVALUATION.md).
- [Load test](LOAD_TEST.md), [game day](GAME_DAY.md) and [staging check](STAGING_CHECK.md).
- Launch post, December 3, in the course Slack:
  [announcement](https://nyu-cwf8604.slack.com/archives/C0C13TUUZJ5/p1796303391246719).
- [Demo Day slides](demo-day-slides.pdf), as presented live. They list a private storage
  bucket as next; we later closed that as not planned ([F1](READINESS.md#follow-up-work-and-decisions)).

## Feedback we gave

We tried two products as users. Each summary is our feedback in short; the linked
issues hold the details.

**Team 2, Kickoff Handoff.** Faizal, December 6:
[#124](https://github.com/Airbus-A330/OSPSD-Team-2/issues/124), [#125](https://github.com/Airbus-A330/OSPSD-Team-2/issues/125), [#126](https://github.com/Airbus-A330/OSPSD-Team-2/issues/126) and [#127](https://github.com/Airbus-A330/OSPSD-Team-2/issues/127), all labelled
`launch-feedback`.

- Worked: Google sign-in, choosing Dropbox or our storage, and the approval flow. Nothing
  was written before approval, and approving created the Dropbox file, Trello card and
  Calendar event once each, at the approved time.
- Stuck: Calendar refused Google accounts outside NYU (#124). The assistant failed with
  "unusable response" after answering its own questions (#125). Earlier chat turns
  disappeared, and the card offered no way to request changes (#126). Smaller first-run
  problems: a stray sign-in box, no return from a Dropbox sign-up, and an event title
  without the project name (#127). Team 2 closed all four on December 8.
- [#123](https://github.com/Airbus-A330/OSPSD-Team-2/issues/123) answers Team 2's question about what would make their product usable
  by another team: an installable calendar package.

**Team 3, Course Autopilot.** Darsh, December 7:
[#182](https://github.com/Shreyas191/OSPSD-Team-3/issues/182), labelled `launch-feedback`.

- Worked: the main flow. Darsh rejected a proposal, approved a fresh one, and found the
  two Calendar events, two Trello cards and the Dropbox course plan in the providers.
  Reloading kept the results.
- Stuck: the first visit showed "can't reach its service" until a reload. Events had no
  course code, so searching by course found nothing. The results showed IDs and a Dropbox
  path without links. A 5 PM deadline became a 4:30 to 5 PM event with no explanation of
  the default length.

## Feedback we received

| Issue | From | Decision | Change | How we verified it |
| --- | --- | --- | --- | --- |
| [#215](https://github.com/FaizalJnu/OSPSD-TEAM-6/issues/215): the agent asked for approval in chat without showing the review card | Max (Team 2) | Fixed | [#230](https://github.com/FaizalJnu/OSPSD-TEAM-6/pull/230) | Rechecked on staging (55393e9) on December 7 with the reporter's steps: the card with Approve and Reject appeared without the agent asking. |
| [#217](https://github.com/FaizalJnu/OSPSD-TEAM-6/issues/217): which proposal is current, and chat readability | Kristie Lee | Fixed | [#224](https://github.com/FaizalJnu/OSPSD-TEAM-6/pull/224) | Rechecked on staging (55393e9) on December 7: after "make it 45 minutes instead", the old card read "Replaced by a newer proposal" with no buttons. |
| [#219](https://github.com/FaizalJnu/OSPSD-TEAM-6/issues/219): where results go, and the agenda's raw Markdown and UTC times | Kristie Lee | Four of five points fixed. Declined: meeting details next to the card's creation marker, because Team 4's package writes the marker as the whole description | [#231](https://github.com/FaizalJnu/OSPSD-TEAM-6/pull/231) | Rechecked on staging with the reporter's steps: approved a meeting, opened the Calendar link signed in to two Google accounts, read the agenda and checked Connections. |
| [#256](https://github.com/FaizalJnu/OSPSD-TEAM-6/issues/256): an extra title question, and technical text on the card | Dayana (Team 1) | Fixed | [#267](https://github.com/FaizalJnu/OSPSD-TEAM-6/pull/267) | A regression test failed before the fix (the card showed `POST /v1/review-meetings`) and passes after. Prompt tests cover the new default prompt, system_v5. |
| [#257](https://github.com/FaizalJnu/OSPSD-TEAM-6/issues/257): agendas lost with their link | sulphemi | Fixed | [#268](https://github.com/FaizalJnu/OSPSD-TEAM-6/pull/268) | An API test got 404 before the fix and passes after, with two-account and signed-out tests. On staging (2e0b8f4, December 9) the Agendas page is served and asks to sign in. |
| [#258](https://github.com/FaizalJnu/OSPSD-TEAM-6/issues/258): the Usage page showed an error | sulphemi | Fixed | [#266](https://github.com/FaizalJnu/OSPSD-TEAM-6/pull/266) | A routing test failed before the fix with the missing route `/v1/usage`. On staging (2e0b8f4, December 9), `/v1/usage` reaches the user API (401 JSON signed out) instead of the interface. |
| [#255](https://github.com/FaizalJnu/OSPSD-TEAM-6/issues/255): "The agent is busy" | Dayana (Team 1) | Fixed for short waits: the page now resends for the user. The shared limit itself stays ([F10](READINESS.md#follow-up-work-and-decisions)) | [#242](https://github.com/FaizalJnu/OSPSD-TEAM-6/pull/242) made limits configurable. [#307](https://github.com/FaizalJnu/OSPSD-TEAM-6/pull/307) added automatic retries for short waits. | On [December 16](STAGING_CHECK.md#busy-message-before-and-after-pr-307) a title update needed a resend before the fix. After deployment both messages worked on the first send. |
| [#275](https://github.com/FaizalJnu/OSPSD-TEAM-6/issues/275): no meeting details on the card, calendar conflicts, the Calendar expiry date, past dates and smaller points | Niriti (Team 5) | Fixed. Declined: the meeting details on the card, because Team 4's package does not accept a description ([our request](https://github.com/Tyler-Arciniaga/OSPSD-Team-4/issues/187)) | [#310](https://github.com/FaizalJnu/OSPSD-TEAM-6/pull/310), [#312](https://github.com/FaizalJnu/OSPSD-TEAM-6/pull/312) | Each change has tests that failed before it. On staging on December 16, a request for a past date was told first that the time had passed. A request at a busy time got its proposal without the warning, because the agent had run out of tokens before its reply. After #312, the same request on staging warned about the event already at that time. |

## Extra-credit claims

We claim seven extensions.

| Extension | What we built | Evidence | Limits |
| --- | --- | --- | --- |
| Blameless postmortem | [POSTMORTEM.md](POSTMORTEM.md): the storage-bucket exposure, its impact, timeline, causes and owned follow-ups. Written by Debasmith, reviewed by Vikram | [#244](https://github.com/FaizalJnu/OSPSD-TEAM-6/pull/244), linked from the [retrospective](RETROSPECTIVE.md) | Some follow-ups were declined; its table says which |
| Run in the background | Hand off a request, leave, and review one proposal later on the Jobs page. Nothing is written before approval | [#208](https://github.com/FaizalJnu/OSPSD-TEAM-6/pull/208) (design), [#209](https://github.com/FaizalJnu/OSPSD-TEAM-6/pull/209), [#214](https://github.com/FaizalJnu/OSPSD-TEAM-6/pull/214), [#236](https://github.com/FaizalJnu/OSPSD-TEAM-6/pull/236), and the [evaluation](EVALUATION.md#running-in-the-background-207) with a job run on staging | 10 of 12 scenario-1 jobs ended with a correct proposal. All 6 queued jobs waited longer than their target |
| Usage statistics page | Conversations per day, people using it now, and the share of requests that end in an approved change. Counts only, no names | [#238](https://github.com/FaizalJnu/OSPSD-TEAM-6/pull/238), and [#266](https://github.com/FaizalJnu/OSPSD-TEAM-6/pull/266), which fixed the error a tester reported | It counts days in UTC, so its totals differ from the [traction report](TRACTION.md). On December 16 it showed 17 of 96 requests (18%) ending in an approved change, and 13 people, 4 of them returning. That includes our own accounts |
| Live Demo Day presentation | We presented the product live | [Slides](demo-day-slides.pdf) | |
| Security scanning in CI | Semgrep runs on every pull request, and a finding blocks a merge into `main` | [#301](https://github.com/FaizalJnu/OSPSD-TEAM-6/pull/301). The first scan found 44 problems: 25 fixed, 19 accepted, [each with its reason](../../TESTING.md#security-scan-semgrep) | It matches known patterns. It does not check our own access rules or our dependencies |
| Compliance readiness | [CONTROLS.md](CONTROLS.md): who can access data, how changes ship, what we log, and which vendors receive data | [#303](https://github.com/FaizalJnu/OSPSD-TEAM-6/pull/303), with evidence linked for each control | Our own assessment, not an audit. It lists the controls we do not meet |
| Status page | [Status page](https://faizaljnu.github.io/OSPSD-TEAM-6/): our uptime target, its current value and the launch-week incidents | [#305](https://github.com/FaizalJnu/OSPSD-TEAM-6/pull/305). On December 16 it showed 99.92% of production checks succeeding since December 9, against a target of 99% | We set the target after launch week, so we cannot say whether we met it then. The check does not sign in or use the database |

Not claimed: automated deployment gates. There is no signed-in end-to-end gate, and no
deliberately broken release was shown being blocked.

## Submission state

- The launch decision and its restrictions are in [READINESS.md](READINESS.md) (#278).
- The shared-account form was removed in v0.4.0 (#259). Live production 404 checks
  passed signed out on December 16, and the tests in #259 cover signed in.
- The [bucket decision](https://github.com/FaizalJnu/OSPSD-TEAM-6/issues/284#issuecomment-7784232156) keeps public storage off
  under restriction 4 until teardown.
- All five owners' reflections are in the [retrospective](RETROSPECTIVE.md) (#276).
- The Brightspace submission takes the release URL, the full SHA and the extra-credit
  claims above, as in the release checklist in [READINESS.md](READINESS.md#release-checklist).
  This repository record does not submit the form.

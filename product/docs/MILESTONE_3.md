# Milestone 3 submission record

Team 6. Editor: Darsh Shani. Updated December 16, 2026.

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

## Feedback we gave

We tried two products as users. Each summary is our feedback in short; the linked
issues hold the details.

**Team 2, Kickoff Handoff.** Faizal, December 6:
[#124](https://github.com/Airbus-A330/OSPSD-Team-2/issues/124), [#125](https://github.com/Airbus-A330/OSPSD-Team-2/issues/125), [#126](https://github.com/Airbus-A330/OSPSD-Team-2/issues/126) and [#127](https://github.com/Airbus-A330/OSPSD-Team-2/issues/127). Team 2's
repository has no `launch-feedback` label, and we cannot add labels there.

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
| [#219](https://github.com/FaizalJnu/OSPSD-TEAM-6/issues/219): where results go, and the agenda's raw Markdown and UTC times | Kristie Lee | Four of five points fixed. Declined: meeting details next to the card's creation marker, because Team 4's package writes the marker as the whole description; card details are future work F13 | [#231](https://github.com/FaizalJnu/OSPSD-TEAM-6/pull/231) | Rechecked on staging with the reporter's steps: approved a meeting, opened the Calendar link signed in to two Google accounts, read the agenda and checked Connections. |
| [#256](https://github.com/FaizalJnu/OSPSD-TEAM-6/issues/256): an extra title question, and technical text on the card | Dayana (Team 1) | Fixed | [#267](https://github.com/FaizalJnu/OSPSD-TEAM-6/pull/267) | A regression test failed before the fix (the card showed `POST /v1/review-meetings`) and passes after. Prompt tests cover the new default prompt, system_v5. |
| [#257](https://github.com/FaizalJnu/OSPSD-TEAM-6/issues/257): agendas lost with their link | sulphemi | Fixed | [#268](https://github.com/FaizalJnu/OSPSD-TEAM-6/pull/268) | An API test got 404 before the fix and passes after, with two-account and signed-out tests. On staging (2e0b8f4, December 9) the Agendas page is served and asks to sign in. |
| [#258](https://github.com/FaizalJnu/OSPSD-TEAM-6/issues/258): the Usage page showed an error | sulphemi | Fixed | [#266](https://github.com/FaizalJnu/OSPSD-TEAM-6/pull/266) | A routing test failed before the fix with the missing route `/v1/usage`. On staging (2e0b8f4, December 9), `/v1/usage` reaches the user API (401 JSON signed out) instead of the interface. |
| [#255](https://github.com/FaizalJnu/OSPSD-TEAM-6/issues/255): "The agent is busy" | Dayana (Team 1) | Manual resends mitigated on staging. Quota checks remain open under [F10](READINESS.md#future-work). | [#242](https://github.com/FaizalJnu/OSPSD-TEAM-6/pull/242) made limits configurable. [#307](https://github.com/FaizalJnu/OSPSD-TEAM-6/pull/307) added automatic retries for short waits. | On [December 16](STAGING_CHECK.md#busy-message-before-and-after-pr-307) a title update needed a resend before the fix. After deployment both messages worked on the first send. |
| [#275](https://github.com/FaizalJnu/OSPSD-TEAM-6/issues/275): no meeting details on the card, calendar conflicts, the Calendar expiry date | Niriti (Team 5) | Partial on dev. Card details depend on [Team 4 #187](https://github.com/Tyler-Arciniaga/OSPSD-Team-4/issues/187). | [#310](https://github.com/FaizalJnu/OSPSD-TEAM-6/pull/310) and [follow-up #312](https://github.com/FaizalJnu/OSPSD-TEAM-6/pull/312) | A staging proposal lost the conflict warning when the agent stopped early. Recheck the warning and past-date handling after the follow-up deploys. |

## Extra-credit claims

**Claim: blameless postmortem.**

- Deliverable: [POSTMORTEM.md](POSTMORTEM.md), covering the real storage-bucket
  exposure, impact, timeline, contributing causes, containment and owned follow-ups.
- Merged PR: [#244](https://github.com/FaizalJnu/OSPSD-TEAM-6/pull/244).
- Written by Debasmith; reviewed by Vikram. Darsh links it from the retrospective
  and includes this explicit claim for Milestone 3.
- The claim is the documented postmortem. It does not certify that all incident
  follow-ups or live access checks are complete.

Other optional work has separate evidence and verification limits:

| Work | Evidence and remaining verification |
| --- | --- |
| Background agent | [Evaluation](EVALUATION.md#running-in-the-background-207), with measured limits and current findings. The December 6 staging job run is recorded there. |
| Usage page | Merged #238; [#266](https://github.com/FaizalJnu/OSPSD-TEAM-6/pull/266) fixed the gateway error. On December 16 at 7150d4a, the page opened signed in and showed 17 of 96 requests (18%) ending in an approved change and 13 people, 4 returning. Comparing these with the usage query on staging is still open ([F12](READINESS.md#future-work)). |
| Automated deployment gates | Not claimed: there is no signed-in end-to-end gate, and no deliberately broken release was shown being blocked. |

## Submission state

- The launch decision and its restrictions are in [READINESS.md](READINESS.md) (#278).
- The shared-account form was removed in v0.4.0 (#259). Live production 404 checks
  remain open under restriction 5. The [bucket decision](https://github.com/FaizalJnu/OSPSD-TEAM-6/issues/284#issuecomment-7784232156)
  keeps public storage off under restriction 4 until teardown.
- All five owners' reflections are in the [retrospective](RETROSPECTIVE.md) (#276).
- The Brightspace submission takes the release URL, the full SHA and the postmortem
  claim with the #244 link, as in the release checklist in [READINESS.md](READINESS.md#release-checklist).
  This repository record does not submit the form.

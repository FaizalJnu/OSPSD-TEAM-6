# Milestone 3 submission record

Team 6. Editor: Darsh Shani. Updated December 9, 2026.

The final release is v0.4.0 ([#249](https://github.com/FaizalJnu/OSPSD-TEAM-6/issues/249)),
released from `dev` to `main` through [#282](https://github.com/FaizalJnu/OSPSD-TEAM-6/pull/282).
The release before it is [v0.3.0](https://github.com/FaizalJnu/OSPSD-TEAM-6/releases/tag/v0.3.0).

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
- Feedback we filed for other teams: Team 2, by Faizal,
  [#123](https://github.com/Airbus-A330/OSPSD-Team-2/issues/123), [#124](https://github.com/Airbus-A330/OSPSD-Team-2/issues/124), [#125](https://github.com/Airbus-A330/OSPSD-Team-2/issues/125), [#126](https://github.com/Airbus-A330/OSPSD-Team-2/issues/126) and [#127](https://github.com/Airbus-A330/OSPSD-Team-2/issues/127);
  Team 3, by Darsh, [#182](https://github.com/Shreyas191/OSPSD-Team-3/issues/182).
- Feedback we received, each with a visible disposition:
  [#215](https://github.com/FaizalJnu/OSPSD-TEAM-6/issues/215) fixed in #230,
  [#217](https://github.com/FaizalJnu/OSPSD-TEAM-6/issues/217) in #224 and
  [#219](https://github.com/FaizalJnu/OSPSD-TEAM-6/issues/219) in #231, with its card-marker request declined;
  [#256](https://github.com/FaizalJnu/OSPSD-TEAM-6/issues/256), [#257](https://github.com/FaizalJnu/OSPSD-TEAM-6/issues/257) and [#258](https://github.com/FaizalJnu/OSPSD-TEAM-6/issues/258) fixed in #267, #268 and #266;
  [#255](https://github.com/FaizalJnu/OSPSD-TEAM-6/issues/255) and [#275](https://github.com/FaizalJnu/OSPSD-TEAM-6/issues/275) planned (future work F10 and F13 in
  [READINESS.md](READINESS.md#future-work)).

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
| Usage page | Merged #238; [#266](https://github.com/FaizalJnu/OSPSD-TEAM-6/pull/266) addresses the reported gateway error. Comparing it with the usage query on staging is [future work F12](READINESS.md#future-work). |
| Automated deployment gates | Not claimed: there is no signed-in end-to-end gate, and no deliberately broken release was shown being blocked. |

## Submission state

- The launch decision and its restrictions are in [READINESS.md](READINESS.md) (#278).
- The shared-account form is removed (#259); its 404 checks on production are part of
  v0.4.0. Storage isolation is restriction 4 and future work F1.
- All five owners' reflections are in the [retrospective](RETROSPECTIVE.md) (#276).
- The Brightspace submission takes the release URL, the full SHA and the postmortem
  claim with the #244 link, as in the release checklist in [READINESS.md](READINESS.md#release-checklist).
  This repository record does not submit the form.

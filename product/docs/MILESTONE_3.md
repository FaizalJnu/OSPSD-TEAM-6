# Milestone 3 submission record

Team 6. Editor: Darsh Shani. Updated December 9, 2026.

Draft: the final release and Brightspace submission remain pending. The last
published release is [v0.3.0](https://github.com/FaizalJnu/OSPSD-TEAM-6/releases/tag/v0.3.0).
[#249](https://github.com/FaizalJnu/OSPSD-TEAM-6/issues/249) tracks the proposed
v0.4.0 release. Record its actual tag, full commit SHA, deployment and smoke evidence
before submitting; do not use an earlier SHA as the final candidate.

## Product and evidence

- Production: https://dsm.packapunch.xyz
- Staging: https://dsm-staging.packapunch.xyz
- [Getting started](../../interface/GETTING_STARTED.md), [brief](BRIEF.md),
  [design](DESIGN.md) and [public project board](https://github.com/users/FaizalJnu/projects/1).
- [Readiness and launch decision](READINESS.md), [traction](TRACTION.md),
  [retrospective](RETROSPECTIVE.md) and [evaluation](EVALUATION.md).
- [Load test](LOAD_TEST.md), [game day](GAME_DAY.md) and [staging check](STAGING_CHECK.md).
- Darsh's cross-team product review: [Team 3 feedback #182](https://github.com/Shreyas191/OSPSD-Team-3/issues/182).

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
| Background agent | [Evaluation](EVALUATION.md#running-in-the-background-207), with measured limits and current findings. Final release scope and deployed checks remain in #249. |
| Usage page | Merged #238; [#266](https://github.com/FaizalJnu/OSPSD-TEAM-6/pull/266) addresses the reported gateway error. A signed-in staging comparison remains pending. |
| Automated deployment gates | A signed-in end-to-end gate and deliberately broken release blocking promotion are not established in the current record. |

## Before submission

- Record the team's actual launch decision and restrictions in READINESS.md.
- Resolve the shared-account form and storage-isolation release gates; record the
  deployed revision and required live checks, with cleanup.
- Add remaining owners' personal reflections and the final release evidence.
- Include the postmortem claim and PR link in the Brightspace submission itself.
  This repository record does not submit the form.

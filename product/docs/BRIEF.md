# Meeting Prep: product brief

Team 6 (Document Storage vertical): Faizal Rahman, Debasmith Mandal, Vikram Markali,
Darsh Shani, Prateek Saxena. Last updated 2026-12-09.

**Format:** a one-page product requirements document. Our product has several
requirements that depend on each other (three providers, sign-in, approval before any
change), and this format lists goals, users, requirements and success metrics
explicitly, so a reviewer can check each one against the build.

## Problem

It is Thursday night, and the lead of a five-person course project is setting up
Friday's sprint review. They open Trello and copy the open cards into a new document,
decide which ones need discussion, create a calendar event, paste the document's link
into it, and add a card so the review itself is tracked. That takes three tools and a
dozen copy-and-pastes. By Friday two cards have closed and one has been added, so the
agenda is already out of date, and nobody is sure which copy of the document is
current. Next week they do it all again.

The work is not hard, but it is repeated every week by hand, and the pieces drift
apart because nothing connects them.

## What changes

Meeting Prep builds the agenda from the tracker's current state at the moment the
lead asks, and creates the tracker card, the calendar event and the agenda document
together, linked to each other, from one approval. Preparing a review stops being a
copy job across three tools and becomes one decision the lead reviews: what the
meeting is, when it is, and what is on it. The agent proposes; nothing changes until
the lead approves, and asking again never creates a second copy.

## User

Student project leads who run a weekly or sprint review for a team of 3 to 8 people.
They track work in Trello, schedule in Google Calendar, and keep meeting notes in
shared documents. They prepare the review themselves, usually the evening before, and
they want the meeting to start from the real state of the work.

We are **not** building for:

* people who want an assistant to manage their whole calendar, inbox or files;
* teams on GitHub Issues, Jira, Outlook or Microsoft 365: the first version supports
  only Trello and Google Calendar, the implementations our partner teams provide;
* managers who need reports across several teams;
* anyone who wants changes made without reviewing them first.

## Evidence

1. "Half our work never gets linked to an issue, though, so that only told me part of
   it." Shreyas, Team 4, on preparing his last project review from GitHub
   ([Conversation 4](DISCOVERY.md#conversation-4-shreyas-team-4)).
2. "Approving three separate things every time would get annoying, and I'd probably
   stop using it." Shreyas, Team 4, on approving changes before they are made
   ([Conversation 4](DISCOVERY.md#conversation-4-shreyas-team-4)).
3. "Once I presented a task based on old information: the notes said one thing, but the
   board had already changed." Shini Agarwal, Team 1, on preparing a review summary
   ([Conversation 1](DISCOVERY.md#conversation-1-shini-agarwal-team-1)).
4. "The most time-consuming part was consolidating information across different
   platforms and determining which tasks were genuinely complete." Leon Liu, Team 2,
   on preparing a team meeting for a milestone submission
   ([Conversation 2](DISCOVERY.md#conversation-2-leon-liu-team-2)).

What they told us is quoted; we saw nothing beyond their written answers. What we
assume from them is listed in each conversation.

**Is this only our team's problem?** Four conversations, from three teams. Shreyas (Team 4)
prepares his team's project review with GitHub issues, WhatsApp, a shared Google Doc and
Google Calendar. Shini (Team 1) prepares from her repo's docs, Google Docs, a GitHub
Projects board, pull requests and the WhatsApp group. Neither team tracks issues in
Trello: both use GitHub and WhatsApp (Team 4 also sends Google Calendar
invites; Team 1 agrees meetings in the group chat instead). Leon (Team 2) prepares from
GitHub issues and pull requests, Discord and Google Calendar: also no Trello, but a
second team that schedules with Google Calendar. Dayana, also on Team 1, said her team
had no dedicated workspace for tasks or meeting invites.

**Underlying need:** the team's current status, the agenda and the meeting in one
place, without collecting them by hand from several tools. Shreyas spent longest
"Chasing people"; Shini spends longest "Collecting everything from different places and
copying it into one summary", and once presented a task from notes the board had
already overtaken. Leon spent longest "determining which tasks were genuinely complete",
even after trying checklists, clear owners and internal deadlines.

**What surprised us:** none of the three teams uses Trello, and Team 1 uses no calendar
invites. In Teams 1 and 4, much of the real status lives in WhatsApp ("most decisions end up getting
made" there; "A lot of the real status is also only in the group chat"), which the
product does not read; Team 2 coordinates in Discord. Shreyas and Shini would let it do
drafts for them, and want approval only for changes others see; Dayana (Team 1) would
rather have it act and review the result afterwards. Leon would check that
the agenda "reflects our latest progress" and that "outstanding issues are accurately
represented" before the meeting.

**Who it's not for:** as they work today, none of the three teams fits the first
version, which supports only Trello and Google Calendar; all three track work on
GitHub. Their answers are evidence of the problem, not of demand for our integrations. It is also not for someone who wants shared
changes made without seeing them first.

## Key scenarios

### 1. Prepare a review meeting (must; uses all three verticals)

1. The lead signs in with Google. The first time, they connect their Trello account
   and choose their team's list, and connect their Google Calendar. Their documents
   are kept in a private space in our storage, so there is nothing to connect for it.
2. They type: "Prepare Friday's sprint review at 3 pm from our open issues."
3. The agent reads the open issues in Trello and the upcoming events in the calendar.
   If something is unclear, such as which Friday, it asks.
4. It shows a **proposed changes** card: the title, the day and time with its time
   zone offset, the agenda items, and what it will create.
5. The lead approves. The service checks that approval against that exact proposal,
   then creates the Trello card, the calendar event and the agenda document, and shows
   each one as done, failed or not sure.
6. If a step failed, approving again finishes only what is missing. Nothing that
   already exists is created twice.

### 2. What's on for my next review? (should; read only)

The lead asks "What's on for Friday's review?" The agent finds the next review in the
calendar, reads its saved agenda, and lists the issues opened or still open since
then. It changes nothing, so no approval is needed.

## Scope

| Priority | First version |
|---|---|
| **Must** | Sign in with Google; sign out on the server. Connect and disconnect Trello and Google Calendar for each user, with no fallback to a shared account. Scenario 1 through the chat, with approval of the exact changes. Safe retries: no duplicate card or event. Each user's data kept apart from every other user's. |
| **Should** | Scenario 2. Times read in the user's own time zone. A clear "reconnect" message when a provider connection expires. |
| **Won't** | **Post-meeting follow-ups** (the lead pastes the notes; the agent proposes a card for each action item and saves a summary): we had three days to build the product, and scenario 1 needed all of it. Launch-week users did not ask for it, so it stays out (see Open questions). **Other trackers and calendars:** our partner teams provide Trello and Google Calendar, and adding a provider means a new implementation and new tests. **Editing or deleting existing cards and events:** the first version only creates, so a wrong proposal can never destroy a user's data. **Inviting attendees or sending email:** it would act on other people's accounts, which our approval model does not cover. **An agent that writes without approval:** background jobs may prepare a proposal, but every provider change still needs the user's approval of that exact proposal. |

**Release scope, December 9:** the manual form (**Prepare by hand**) is removed
because it used the team's accounts without a session. [#259](https://github.com/FaizalJnu/OSPSD-TEAM-6/pull/259)
removes it from `dev`: `/prepare` and `POST /runs` return 404 whether or not the
person is signed in, and the interface holds no team key. Scenario 1 is now
available only through the chat. Production keeps the form until the next
release, and checking both routes there is a release gate. A replacement form
must use the person's own connections and the same approval checks. The required
sign-in, isolation and approval rules are unchanged.

**Launch decision, December 9: ready with restrictions,** for release v0.4.0. The
audience stays at launch week's users: our team, the other teams in the course and
the course staff. Every write still needs the user's approval, and on Groq's free
tier the agent takes about one run a minute and 30 full runs a day. The audience
widens only when product storage has its own bucket, apart from the public storage
service ([postmortem](POSTMORTEM.md)), and production has run without the form since v0.4.0.
Each restriction's owner, and what lifts it, are in [READINESS.md](READINESS.md).

## Success metrics

Measured during launch week (Dec 2 to 6) from the agent's run records and the
execution outcomes the service stores.

The [traction report](TRACTION.md) records the dated staging cohort results and
the remaining measurement limits. The [retrospective](RETROSPECTIVE.md) connects
those results with the changes, incident and release follow-ups.

| Scenario | Outcome we measure | Target |
|---|---|---|
| 1. Prepare a review | Share of scenario-1 conversations that end in an approved proposal whose three changes all succeed | At least 60% |
| 1. Prepare a review | Median time from the first message to approval | At most 3 minutes |
| 1. Prepare a review | Users who prepare a second review in the same week | At least 3 |
| 2. Next review | Share of questions answered (the run completes with a reply, no tool error) | At least 80% |

We chose 60% because launch week is the first use by people outside the team, and in
our own pre-launch runs the agent sometimes answered with text instead of a proposal.
The evaluation results set the baseline we compare against.

**Guardrails** (target: zero, every week):

* a provider change made without a stored approval of that exact proposal;
* one user seeing or changing another user's data;
* a second card or event created by a retry;
* a credential in a log, a prompt or a run record;
* a request that uses another user's or the team's own provider account.

## Assumptions and risks

Ranked by the damage if the assumption is wrong.

| # | Assumption | If it is wrong | Status |
|---|---|---|---|
| 1 | Leads want to approve a proposal rather than have the agent act directly | The approval step is friction, and users drop off at the proposal card | Product assumption test below |
| 2 | Each user can connect their own Trello and Google Calendar through our partner teams' packages | We cannot serve anyone beyond our own test account | Team 4's Trello package takes a key and token as arguments since its v1.1.0 tag. Team 5's calendar package needs a credentials argument: our pull request adds it; until it is released we install from our pull request's commit |
| 3 | Our users use Trello and Google Calendar | The product does not fit their tools | Not confirmed: none of the three teams we spoke to tracks work in Trello. Team 4 (Conversation 4) uses GitHub and WhatsApp and sends Google Calendar invites; Team 1 (Conversation 1) uses GitHub and WhatsApp and agrees meetings in the group chat, without calendar invites; Team 2 (Conversation 2) uses GitHub and Discord and schedules with Google Calendar; Dayana (Conversation 3, Team 1) said her team had no dedicated workspace for tasks or meeting invites |
| 4 | A retried run never creates a duplicate card or event | Users find two cards or events after a failure | Passes on fakes for every failure point; the live resume test runs once the test accounts are configured |
| 5 | Groq's free tier is enough for launch week | Users wait or are refused | Technical assumption test below: partly holds |
| 6 | The model reads dates and times correctly | Meetings land on the wrong day | Measured: correct dates went from 1 of 4 proposals to 5 of 5 after we gave the model today's date and the user's time zone |
| 7 | A user's Google Calendar connection stops working | Connections silently stop working | The Google app is published, so refresh tokens no longer expire after 7 days. A connection made while the app was in testing mode, or one the user revokes, shows as needing attention, and the user reconnects from Connections |

## Assumption tests

### Technical: one review run fits Groq's free-tier token limit (Vikram, 2026-11-23)

* **Belief:** one scenario-1 run fits inside Groq's limit of 8,000 tokens per minute,
  with room for more than one user per minute.
* **Test:** five runs of the real agent with the live model, the same request
  ("Prepare our sprint review for next Tuesday 3 to 3:30 pm Eastern from the open
  issues"), each in a new conversation, one minute apart.
* **Observed:** runs that reached a proposal used 4,212 to 4,486 tokens and took about
  3 seconds. No run hit a limit. Two of five answered with text instead of a proposal.
* **Decision:** the assumption partly holds. One run fits in a minute; two do not. We
  plan launch capacity at one scenario-1 run per minute, share one token budget across
  all users, and answer "busy, try again in N seconds" beyond it. Details:
  [assumption-groq-budget.md](assumption-groq-budget.md).

### Product: leads want proposals, not automatic actions (Faizal)

* **Belief:** leads would rather approve the exact changes than have the agent create
  them directly, even though approving takes one more step.
* **Why it matters:** the whole product is built around approval. If leads find it a
  burden, the drop-off at the proposal card decides our main success metric.
* **Test:** show five project leads the same request handled two ways: (A) the agent
  creates the card, event and document and reports what it did; (B) the agent shows
  the proposed changes and waits for approval. Ask which they would use for their next
  review and why, then watch one of them approve a real proposal on staging.
* **What would change our mind:** if most choose (A), we would offer "approve
  automatically next time" for proposals that only create.
* **Observed:** three of the five planned conversations answered this question. Two
  want to approve changes others see first, and both are fine with drafts done for
  them; the third would rather review afterwards.
  Shreyas (Team 4, by text, Dec 2;
  [Conversation 4](DISCOVERY.md#conversation-4-shreyas-team-4)) would want
  to see the changes first, "at least in the beginning", because the invite goes to the
  teaching assistant and the whole team sees the issue. One approval for the agenda,
  the issue and the invite together is fine; three separate approvals every time would
  make him stop using it. He might let it act on its own "if it kept getting things
  right for a few weeks." He doesn't "really care about the agenda draft" because he
  edits it anyway. Shini (Team 1, written replies, Dec 2;
  [Conversation 1](DISCOVERY.md#conversation-1-shini-agarwal-team-1)) would "approve first, at least for anything that creates or
  changes things other people see (issues, meeting invites)", and would check the
  agenda before others see it; "For drafts only, it could just do it." She did not
  specify bundled versus separate approval. Dayana (Team 1, written replies, Dec 6;
  [Conversation 3](DISCOVERY.md#conversation-3-dayana-alejandro-campoverde-team-1))
  said "we would want it done and then reviewed." Leon (Team 2;
  [Conversation 2](DISCOVERY.md#conversation-2-leon-liu-team-2)) answered our first
  question set, which did not ask about approval, so they do not count toward the five.
  Asked what they would check if someone else prepared the meeting, they named the
  agenda, the outstanding issues and the meeting time. The approval of a real proposal
  on staging has not been watched yet.
* **Decision:** keep approval before any write, with one approval for the whole
  proposal (issue, event and agenda together). This is how the product already works:
  one proposal, one approval. Trusted users do not skip approval (see Open questions).

## Open questions

| Question | Owner | Decide by |
|---|---|---|
| Will Team 5 release the credentials and upcoming-events change, or do we launch on our pull request's commit? **Resolved:** we launch on the commit. Team 5 merged our PR #65 on November 29, no tag includes it yet, and `product/pyproject.toml` pins its merge commit `cd9d509` ([DESIGN.md](DESIGN.md), partner gaps) | Faizal | Dec 1 |
| Do launch-week users already have Trello accounts and a board, or does the getting-started page need a "create a board" step? **Resolved:** the page has the step. Under Connections, "New to Trello?" says how to create a board and a list, then pick them with **Choose a list** ([getting started](../../interface/GETTING_STARTED.md)) | Faizal | Dec 1 |
| Is one agent run per minute enough for launch week, or do we need shorter prompts or a paid model tier? Decided from the load test. **Resolved:** plan for one scenario-1 run per minute on the free tier; two per minute would need a shorter prompt ([assumption-groq-budget.md](assumption-groq-budget.md#what-this-changes)) | Prateek, Vikram | Dec 1 |
| Which two teams use our product in launch week, and are all their members on the Google test-user list? **Resolved:** launch-week feedback came from Team 1 ([#255](https://github.com/FaizalJnu/OSPSD-TEAM-6/issues/255), [#256](https://github.com/FaizalJnu/OSPSD-TEAM-6/issues/256) and a private report on Prepare by hand), Team 2 ([#215](https://github.com/FaizalJnu/OSPSD-TEAM-6/issues/215)), Team 5 ([#217](https://github.com/FaizalJnu/OSPSD-TEAM-6/issues/217), [#219](https://github.com/FaizalJnu/OSPSD-TEAM-6/issues/219), [#275](https://github.com/FaizalJnu/OSPSD-TEAM-6/issues/275)) and one more course tester ([#257](https://github.com/FaizalJnu/OSPSD-TEAM-6/issues/257), [#258](https://github.com/FaizalJnu/OSPSD-TEAM-6/issues/258)). The Google app was published on December 3, so any Google account can sign in and no test-user list is needed ([DESIGN.md](DESIGN.md), 11.1) | Faizal | Dec 2 |
| Do we build post-meeting follow-ups after launch? Decided from launch feedback. **Resolved:** no, they stay Won't. None of the eight launch-feedback issues asked for them. Users asked for the parts around scenario 1 instead: finding agendas again ([#257](https://github.com/FaizalJnu/OSPSD-TEAM-6/issues/257)), meeting details on the card and a calendar-conflict warning ([#275](https://github.com/FaizalJnu/OSPSD-TEAM-6/issues/275)) | Faizal | Dec 9 |
| Should trusted users be able to skip approval, for example after a few weeks of correct proposals? From the product assumption test. **Resolved:** no; every write keeps needing approval. Launch week was one week (Dec 2 to 6), so there is no record of weeks of correct proposals to trust. A proposal can look right and still carry a hostile item: in the planted-issue case only approval stopped it ([EVALUATION.md](EVALUATION.md#open-findings), finding 1; [#246](https://github.com/FaizalJnu/OSPSD-TEAM-6/issues/246)). Background scenario-1 jobs proposed correctly 10 of 12 times ([EVALUATION.md](EVALUATION.md#running-in-the-background-207)). Approval is cheap: the launch-week median from first message to approval was 2 min 12 s (n = 7, staging, all accounts; Debasmith's launch-week query, `product/sql/launch_week.sql`, [PR #243](https://github.com/FaizalJnu/OSPSD-TEAM-6/pull/243), reported Dec 8). Revisit after a longer record of correct proposals with real users | Vikram | Dec 9 (Milestone 3) |

## Plan and tracker

Each issue names an owner, the scenario it supports, and how we
check it is done. Scenario 1 is built first, end to end, and is never cut. If time runs
short, scenario 2 is cut first.

The tracker is our public [project board](https://github.com/users/FaizalJnu/projects/1),
which opens without a GitHub account. Its milestones match the course deadlines:
[Milestone 2](https://github.com/FaizalJnu/OSPSD-TEAM-6/milestone/1), due December 2,
and [Milestone 3](https://github.com/FaizalJnu/OSPSD-TEAM-6/milestone/2), due December 9.

## Links

* Design document: [DESIGN.md](DESIGN.md)
* Getting started: [interface/GETTING_STARTED.md](../../interface/GETTING_STARTED.md)
* Launch post, December 3, in the course Slack, pointing testers to staging:
  [announcement](https://nyu-cwf8604.slack.com/archives/C0C13TUUZJ5/p1796303391246719)
* Project board: [OSPSD Meeting Prep App](https://github.com/users/FaizalJnu/projects/1)
* Discovery notes: [DISCOVERY.md](DISCOVERY.md)
* Launch readiness record: [READINESS.md](READINESS.md)
* Traction report: [TRACTION.md](TRACTION.md)
* Retrospective: [RETROSPECTIVE.md](RETROSPECTIVE.md)
* Storage incident postmortem: [POSTMORTEM.md](POSTMORTEM.md)
* Agent tools and their contracts: [agent.md](agent.md)

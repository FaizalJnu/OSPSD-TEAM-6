# Meeting Prep: discovery notes

Team 6. Linked from the [product brief](BRIEF.md). Last updated 2026-12-05.

Each note separates three things: what the person **said** (quoted where we can), what
we **observed**, and what we **assume**. A feature someone asked for is recorded as a
clue to a need, not as a requirement. We did not pitch the product in these
conversations; we asked how the person does the job today.

The recorded answers cover these questions:

1. How did you prepare for your last project review? What did you open, and in what order?
2. What took longest, or what did you forget?
3. Where do issues, meeting invites and notes live?
4. Would you approve an assistant's proposed changes first or have it act automatically, and why?

## Team discussion

**Pending: added when the notes arrive (owner Vikram, Dec 3).**

## Conversations

Conversations 1 and 4 are recorded. Conversations 2 and 3 still await their notes.

## Conversation 1: Shini Agarwal, Team 1

Written replies collected by Darsh Shani. Role/tool clarifications received
December 2, 2026. Darsh's discovery submission is recorded.

Shini is one of five developers and owns the backend API and database. She reviews
teammates' PRs and set up their milestones, issues and project board. Her team has
no fixed lead; whoever coordinates that week collects everyone's status.

### What she told us (her words)

1. How she prepares for a project review:
"I start with our notes and docs to remember what we decided: the design doc and runbooks in our GitHub repo, and shared drafts in Google Docs. Then I open the GitHub Projects board and recent pull requests to see what's done and what's open. Then I scroll the WhatsApp group chat to check when we're meeting and what changed since the last update. Finally I copy the important bits into one summary."

2. What takes longest or goes wrong:
"Collecting everything from different places and copying it into one summary takes the longest. Once I presented a task based on old information: the notes said one thing, but the board had already changed."

3. Where issues, notes and meetings live:
"Issues and pull requests are on GitHub (a GitHub Projects board), notes are markdown files in our repo plus Google Docs, and meetings are agreed in our WhatsApp group chat rather than with calendar invites. A lot of the real status is also only in the group chat, which makes it harder."

4. Product assumption test (approve first, or done for you):
"I'd want to approve first, at least for anything that creates or changes things other people see (issues, meeting invites). A wrong meeting invite or a duplicate issue is annoying to undo, and I'd want to check the agenda before others see it. For drafts only, it could just do it."

### What we saw

The supplied material consists of written replies. No direct workflow observation
or outside-user product test was provided with these notes.

### What we assume

- Combining current information from several tools could reduce preparation work
  and the risk of presenting stale status.
- Fit with our Trello/Google Calendar integrations remains unvalidated: she
  describes GitHub Projects and WhatsApp as her current workflow.
- She wants approval before shared changes. She did not specify whether she
  prefers one bundled approval or separate approvals.

## Conversation 2: from Debasmith

**Pending: added when the notes arrive (owner Vikram, Dec 3).**

## Conversation 3: from Prateek

**Pending: added when the notes arrive (owner Vikram, Dec 3).**

## Conversation 4: Shreyas, Team 4

Shreyas, Team 4. By text, Dec 2, 2026. Notes by Vikram.

### What he told us (his words)
1. How he prepared for his last project review:
"Honestly, it was kind of all over the place. The night before, I went on GitHub and looked at what had closed recently. Half our work never gets linked to an issue, though, so that only told me part of it. Then I scrolled back through our WhatsApp group to figure out what people had said they were working on. I opened the Google Doc from the last review mostly to reuse the headings. The calendar invite was the last thing I did, maybe an hour before I sent it out."

2. What took longest, or what he forgot:
"Chasing people. I asked in the group for everyone to post what they'd finished and got like two replies, so I had to message the rest one by one. One person didn't answer until the next morning. Also, I forgot to put the doc link in the invite, so the first ten minutes of the meeting was people asking where the agenda was."

3. Where issues, invites and notes live:
"Issues are on GitHub, but not everything makes it there. Invites go on Google Calendar. Notes are in one shared Google Doc, and we just keep adding the new date at the top. Everything else is in WhatsApp, which is honestly where most decisions end up getting made."

4. Product assumption test (approve first, or done for you):
"I'd want to see it first, at least in the beginning. I don't really care about the agenda draft because I'm going to edit it anyway. But the invite goes to the teaching assistant and the whole team sees the issue, so if the title is wrong or the time clashes with someone's class, that's on me. If it showed me the agenda, the issue and the invite together and I could approve them all at once, that's fine. Approving three separate things every time would get annoying, and I'd probably stop using it. If it kept getting things right for a few weeks, I might just let it do them."

### What we saw
Nothing beyond his written answers.

### What we assume
- Collecting status from teammates is the slowest part of preparing a review.
- One approval for all the changes together is acceptable. Separate approvals for each change are not.

## What we learned

Based on two written conversations (1 and 4). We revisit each point when
conversations 2 and 3 are in.

* **Is this only our team's problem?** Both respondents describe gathering status
  across tools. Shreyas (Team 4) prepares reviews using GitHub, WhatsApp, a Google
  Doc and Google Calendar. Shini (Team 1) prepares her backend/database status using
  repository docs, Google Docs, GitHub Projects/PRs and WhatsApp.
* **The underlying need:** getting the team's current status, the agenda and the
  invite into one place, linked to each other, without chasing each teammate or
  checking several tools. Shreyas spent longest on "Chasing people", and forgetting
  "to put the doc link in the invite" cost the first ten minutes of the meeting.
  Shini describes presenting stale task status after the board had changed.
* **What surprised us:** both respondents track issues on GitHub rather than Trello.
  Shini coordinates meetings in WhatsApp; Shreyas uses Google Calendar. Both describe
  status in group chat, which the product does not read. The brief's Trello/Calendar
  assumption remains unconfirmed. Both want approval before shared changes, but
  only Shreyas explicitly accepts one approval for the whole proposal. Shini allows
  automatic drafts and does not specify bundled versus separate approval.
* **Who this is not for:** the first version's Trello-only tracker integration does
  not cover either respondent's described GitHub workflow. Their answers support
  approval before visible changes, without establishing that they would adopt our
  current integrations.

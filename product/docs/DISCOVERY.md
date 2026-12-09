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

Conversations 1, 3 and 4 are recorded. Conversation 2 still awaits its notes.

## Conversation 1: Shini Agarwal, Team 1

Shini Agarwal, Team 1. Written replies, Dec 2, 2026. Notes by Darsh.

Role: backend API and database developer. She reviews PRs and set up the team's GitHub
tracker. Her team has no fixed lead; coordination rotates.

### What she told us (her words)
1. How she prepares for a review:
"I start with our notes and docs to remember what we decided: the design doc and runbooks in our GitHub repo, and shared drafts in Google Docs. Then I open the GitHub Projects board and recent pull requests to see what's done and what's open. Then I scroll the WhatsApp group chat to check when we're meeting and what changed since the last update. Finally I copy the important bits into one summary."

2. What takes longest or goes wrong:
"Collecting everything from different places and copying it into one summary takes the longest. Once I presented a task based on old information: the notes said one thing, but the board had already changed."

3. Where their work lives:
"Issues and pull requests are on GitHub (a GitHub Projects board), notes are markdown files in our repo plus Google Docs, and meetings are agreed in our WhatsApp group chat rather than with calendar invites. A lot of the real status is also only in the group chat, which makes it harder."

4. Product assumption test (approve first, or done for you):
"I'd want to approve first, at least for anything that creates or changes things other people see (issues, meeting invites). A wrong meeting invite or a duplicate issue is annoying to undo, and I'd want to check the agenda before others see it. For drafts only, it could just do it."

### What we saw
Nothing beyond her written answers. Darsh did not observe her workflow.

### What we assume
- Consolidating current information across tools is a problem she described.
- She wants approval before changes others see.
- She did not specify bundled versus separate approval.
- Her team uses GitHub and WhatsApp, so these answers do not establish demand for our
  Trello and Google Calendar integrations.

## Conversation 2: from Debasmith

**Pending: added when the notes arrive (owner Vikram, Dec 3).**

## Conversation 3: Dayana Alejandro Campoverde, Team 1

Dayana Alejandro Campoverde, Team 1. Written replies, Dec 6, 2026. Notes by Prateek.

Role: backend.

### What she told us (her words)
1. How her team prepares for a review:
"My team didn't really do standups tbh but basically we would cover how we want to split up the work if anyone had any preference."

2. What takes longest:
"I think just generally understanding the technical scope with the team would take time to see how to actually split."

3. Where their work lives:
"We didn't have a dedicated workspace for tasks/meeting invites."

4. Product assumption test (approve first, or done for you):
"I think we would want it done and then reviewed."

### What we saw
Nothing beyond her written answers. Prateek did not observe her workflow.

### What we assume
- Agreeing the technical scope and splitting the work is the slow part she described.
- She would let the assistant act first and review the result afterwards. Conversations 1 and 4 want approval before changes others see.
- Her team had no dedicated workspace for tasks or meeting invites, so these answers do not establish demand for our Trello and Google Calendar integrations.
- She is on Team 1, like Shini (Conversation 1), so this conversation adds no new team.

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

Based on two conversations so far (Conversations 1 and 4). We revisit each point when
conversations 2 and 3 are in.

* **Is this only our team's problem?** Shreyas (Team 4) prepares his team's project
  review too. He used GitHub issues, the team's WhatsApp group, a shared Google Doc and
  Google Calendar. His team tracks issues on GitHub, not Trello, and "not everything
  makes it there." Shini (Team 1) prepares from her repo's docs, Google Docs, a GitHub
  Projects board, pull requests and the WhatsApp group, and copies "the important bits
  into one summary." Neither team tracks issues in Trello; both use
  GitHub and WhatsApp. Team 4 sends Google Calendar invites, while Team 1 agrees
  meetings in the group chat "rather than with calendar invites."
* **The underlying need:** getting the team's current status, the agenda and the
  invite into one place, linked to each other, without chasing each teammate or
  checking several tools. He spent longest on "Chasing people", and forgetting "to put
  the doc link in the invite" cost the first ten minutes of the meeting. Shini spends
  longest "Collecting everything from different places and copying it into one
  summary", and once presented a task from notes that no longer matched the board.
* **What surprised us:** his team tracks issues on GitHub, not Trello, even though Team 4
  builds the Trello package we use. The tracker shows only part of the work ("Half our
  work never gets linked to an issue"), and "most decisions end up getting made" in
  WhatsApp, which the product does not read. In the brief we changed assumption 3 (our
  users use Trello) to "not confirmed". On approval he confirmed what the product
  already does: one approval for the whole proposal, not one per change. Both say
  "a lot of the real status" or "most decisions" live in WhatsApp, not in a tracker.
  Both are fine with drafts done for them, and want approval only for changes others
  see.
* **Who this is not for:** the brief already rules out teams on GitHub Issues, so the
  first version does not fit Team 4 as it works today. It is also not for someone who
  wants changes made without seeing them first, at least at the start: "I'd want to
  see it first, at least in the beginning." Team 1 also does not use calendar invites
  for its meetings.

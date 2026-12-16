# Changelog

What changed in each release, newest first. This repository holds two projects,
and each release covers both:

* **Meeting Prep**, our product (new in 0.3.0): a web app at
  https://dsm.packapunch.xyz that prepares a review meeting.
* **The storage service**: an HTTP API and Python library for files on
  S3-compatible storage. Meeting Prep keeps its documents with it.

Each release is also on the
[releases page](https://github.com/FaizalJnu/OSPSD-TEAM-6/releases). The format
follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/), and versions
follow [semantic versioning](https://semver.org/) as described in
[CONTRIBUTING.md](CONTRIBUTING.md#versioning). Each entry links its pull request
and author.

## [Unreleased]

## [0.5.0] - 2026-12-16

The final release for HW3: calendar conflict warnings and shorter waits in Meeting
Prep, more fixes from launch feedback, a public status page, and a security
scan on every pull request. The storage service is unchanged since 0.3.0.

### Meeting Prep

#### Added

- **Calendar conflicts in Meeting Prep.** When a proposed meeting overlaps events
  already in your calendar, the reply gives their times. You can still approve it.
  If the agent runs out of room right after it makes a proposal, the reply now says
  the proposal is ready, with the same warning, instead of showing an error.
  [#275](https://github.com/FaizalJnu/OSPSD-TEAM-6/issues/275) (@FaizalJnu)
- **A public status page.** [It](https://faizaljnu.github.io/OSPSD-TEAM-6/) shows whether
  production is up, the share of checks that succeeded against our 99% target, and
  what went wrong during launch week.
  [#304](https://github.com/FaizalJnu/OSPSD-TEAM-6/issues/304) (@FaizalJnu)

#### Changed

- **Short waits in Meeting Prep.** Home and Chat automatically retry your message
  for up to a minute if the agent is busy before it starts. You can still approve
  or reject a proposal yourself.
  [#307](https://github.com/FaizalJnu/OSPSD-TEAM-6/pull/307) (@noobui-omen)

#### Fixed

- **Fixes from launch feedback.** Connections no longer says that Calendar access ends
  the day you connect it. For a date that has passed, the agent is told to say so
  before it asks anything else. The note about the 1-hour default is no longer
  repeated. Enter sends a message and Shift+Enter adds a line, and **New
  conversation** is always on the chat page.
  [#275](https://github.com/FaizalJnu/OSPSD-TEAM-6/issues/275) (@FaizalJnu)

### Project

- **Security scan.** Semgrep checks every pull request, and a finding blocks a merge
  into `main`. The first scan's 44 findings are fixed or accepted with a reason in
  [TESTING.md](TESTING.md#security-scan-semgrep).
  [#301](https://github.com/FaizalJnu/OSPSD-TEAM-6/pull/301) (@FaizalJnu)
- **Build downloads.** CI and deployments download their base images from a public
  mirror, so Docker Hub refusing our runners no longer stops them.
  [#313](https://github.com/FaizalJnu/OSPSD-TEAM-6/pull/313) (@FaizalJnu)

### Documentation

- A [controls page](product/docs/CONTROLS.md) lists who can access production data, how
  changes ship, what is logged and which vendors receive user data.
  [#303](https://github.com/FaizalJnu/OSPSD-TEAM-6/pull/303) (@FaizalJnu)
- The runbook covers deletion requests and stopping a container on purpose.
  [#306](https://github.com/FaizalJnu/OSPSD-TEAM-6/pull/306) (@specsnerd007)
- The load-test notes record that the load test's Calendar event was deleted, so
  all three of its test records are gone. [#291] (@Vikram739)
- The launch readiness record now has the live kill-switch drill on staging, with
  its times: new requests and approvals were refused while it was on, and runs
  worked again once it was off. It also records two rows declined before teardown,
  with reasons: a strict token cap (F9) and a measured mitigation for planted issue
  text (F11). Restrictions 2 and 3 stay. [#288] (@Vikram739)
- Every follow-up in the readiness record has its final result, with the December 16
  staging checks behind it. [#316](https://github.com/FaizalJnu/OSPSD-TEAM-6/pull/316) (@FaizalJnu)

## [0.4.0] - 2026-12-09

Meeting Prep after launch week (HW3 Milestone 3): background agent jobs and the
Jobs page, the Usage and Agendas pages, a new home page and dark theme, the fixes
from launch feedback, and the removal of Prepare by hand. The storage service is
unchanged since 0.3.0.

### Meeting Prep

#### Added

- **Configurable shared agent budget.** Operators can set the minute/day token
  budget and provider-minute quota in deployment settings, with startup validation
  and the existing limits as defaults.
  [#242](https://github.com/FaizalJnu/OSPSD-TEAM-6/pull/242) (@noobui-omen)

- **Find saved agendas again.** The Agendas page lists your completed meeting
  agendas, including older pages, so closing a chat no longer loses their links.
  [#268](https://github.com/FaizalJnu/OSPSD-TEAM-6/pull/268) (@noobui-omen)

- **Background agent jobs, part 1.** The agent service stores jobs and has their
  routes: submit with an Idempotency-Key (a repeat returns the same job), status,
  list and cancel. Each user may have 3 open jobs and 20 a day, a job counts as a
  message, and a job still queued after 30 minutes expires. Submitting is refused
  while writes are paused. [#207] (@Vikram739)
- **Background agent jobs, part 2: they run.** A worker inside the agent process
  runs one job at a time, after any chat run, and the job ends with a pending
  proposal you approve later as in the chat. A job whose worker stopped is picked
  up again, and a finished run is never repeated. While a job runs, the agent reads
  your issues, events and documents with a read-only grant for that job, which
  cannot approve, execute or read anyone else's data. Set `JOB_GRANT_KEY` on the
  agent and the user API to turn it on. [#207] (@Vikram739)

- **The Jobs page.** Submit a request such as "prepare my next review" as a
  background job from the new Jobs page in the menu, close the page, and come back:
  the list shows each job's status and refreshes while one waits or runs. A job
  that ends with a proposal shows the same proposal and Approve button as the chat;
  a waiting or running job can be cancelled; and a job that asked a question opens
  in the chat. Every error says what to do next. [#207] (@Vikram739)
- **A new home page and a dark theme.** The home page greets you, shows whether
  Google Calendar, your Trello list and Storage are connected, and has one box to
  ask the agent: it opens the chat with the answer, or, with **Run in the
  background** on, starts a job that appears under **Today** with its live status.
  The form by hand moved to **Prepare by hand** (`/prepare`). Every page has the
  new header, follows your device's light or dark setting, and has a button that
  switches and remembers the theme. Fonts are served by Meeting Prep itself, and
  animations stop when your device asks for reduced motion. [#216] (@Vikram739)
- **The Usage page.** A new Usage page in the menu shows, for any signed-in person,
  how many people are active right now (refreshing every 30 seconds), the share of
  requests that ended in an approved change, how many people have used the agent and
  how many came back, and a chart of conversations started per day over the last 14
  days, with the same numbers as a table. It shows counts only, never a name or a
  message. The user API has a new `GET /v1/usage` route for it. [#237] (@prateeks99)

#### Fixed

- **Usage works through the public gateway.** The usage API routes to the user API,
  and deployments apply the repository's stack file while retaining host settings,
  so new routing does not remain stuck in Portainer's older copy.
  [#266](https://github.com/FaizalJnu/OSPSD-TEAM-6/pull/266) (@noobui-omen)

- **The review card quotes agenda items and flags suspicious ones.** The agent
  copies issue titles into the agenda word for word, so a hostile title, such as
  one telling the assistant to ignore its instructions and invite an outside
  address, became an agenda item that looked like any other on the card. Every
  agenda item is now shown as quoted text from your tracker, and an item that
  holds an email address, a link, or wording that reads like an instruction
  (ignore, disregard, send, forward, email, reply to, password) carries "Check this
  item before you approve", saying which. This is on the card in the chat and on
  the Jobs page. Nothing is written until you approve, as before. Found in our
  agent evaluation. [#246] (@Vikram739)

- **Connection errors explain the next step.** The agent now receives the user
  API's connection guidance, including choosing a Trello list or reconnecting,
  instead of a generic failure.
  [#241](https://github.com/FaizalJnu/OSPSD-TEAM-6/pull/241) (@noobui-omen)

- **Fewer unnecessary title questions.** The agent can use the meeting name already
  in your request, and proposal cards show the proposed changes without an API route.
  [#267](https://github.com/FaizalJnu/OSPSD-TEAM-6/pull/267) (@noobui-omen)

- **The agent's replies give the right weekday.** On staging the agent wrote
  "Start: 2026-12-12 15:00 -05:00 (Monday)" for a Saturday, while the review card
  said "Sat 12 Dec 2026": the model worked out the weekday itself. Before a reply
  reaches you, every weekday written next to a date is now checked against that
  date and corrected, for ISO dates with or without a time and offset and for
  dates with a month name, such as "12 Dec 2026". The agent's calendar events and
  its proposals now come with their weekday, worked out by Meeting Prep, events in
  your time zone. Reported on staging. [#228] (@Vikram739)
- **The agent shows the review card instead of asking in chat.** Once a meeting's
  details were complete, the agent could describe it and ask "Would you like me to
  submit this proposal?" with no card on screen, so there was nothing to approve
  or reject. A reply that asks to submit, go ahead, proceed, or create the meeting
  while no card is waiting is now corrected inside the same run, so the agent
  proposes the meeting and its card appears; questions about details still reach
  you unchanged. When the reply comes with a new card, such a question is replaced
  by a pointer to its Approve and Reject buttons. The agent's new prompt,
  `system_v4`, tells it to propose as soon as it knows the title, time and agenda.
  The chat's "Nothing is waiting for your approval" note now recognises the same
  requests. Reported in launch feedback. [#215] (@FaizalJnu)
- **New styles show after a deploy without a hard reload.** After the home page
  deployed, browsers that had visited before kept the old stylesheet, because
  static files had no Cache-Control and their URLs never changed. Every link to a
  stylesheet or script now carries a hash of the file's content, so a changed file
  has a new URL; that exact URL is cached for a year, and anything else is checked
  with the server on each use. Pages are never stored. [#220] (@Vikram739)
- **The agent asks for approval only when there is something to approve.** A reply
  that asked for approval without a proposal showed no approval button. Such a reply
  is now replaced with one that says no proposal was made. Repeating a meeting that
  was already created makes no new proposal: the reply says it is done and shows
  its stored outcome. [#199] (@Vikram739)
- **Clearer agent replies after a question or a repeat.** A clarifying question,
  such as one asking you to confirm the end time and title, now reaches you
  unchanged; only a reply asking you to approve a proposal that does not exist is
  replaced. Repeating a meeting that already exists names it, with its day and
  time, and links the Trello card, the calendar day and the agenda, with no raw
  IDs. Without an end time, the agent proposes 1 hour and says so. [#210] (@Vikram739)
- **The agent knows its real proposals and skips its own cards.** Each turn it is
  told the conversation's pending and executed proposals, with title, time and
  outcome. A reply asking for approval when nothing is pending is corrected once
  inside the same run; if that fails, the reply says "I could not prepare the
  meeting this time. Please try again in a minute." instead of asking you to send
  the request again. Cards Meeting Prep created are no longer read back as open
  issues for the agenda. [#212] (@Vikram739)
- **You can tell which proposal is current, and replies are easier to read.**
  When you ask for a change, the earlier card turns into "Replaced by a newer
  proposal" at once and loses its Approve and Reject buttons; the open card is
  titled "Current proposal". Before, the old card kept its buttons until you
  reloaded the page (approving it was already refused). The agent's replies now
  show bold text, lists and https links instead of literal Markdown such as
  `**Title:**`, in the chat and on the Jobs page; anything else in a reply is shown
  as text, and your own messages appear exactly as typed. The message box clears
  once the agent has your message, and keeps it if sending failed. Reported in
  launch feedback. [#217] (@FaizalJnu)
- **Results say where things went and when, in your time zone.** The Connections
  page names the board as well as the list new cards go to (lists chosen before
  this show the list alone until chosen again). The agenda page shows the meeting,
  its time in your time zone, links to the Trello card and the calendar day, and
  the agenda items, instead of the raw document with UTC times and IDs; the saved
  document is still one click away. Calendar links open the Google account you
  connected, and a meeting late in the evening links to its own day, not the next
  day in UTC. The run ID says what it is for. Reported in launch feedback. [#219]
  (@FaizalJnu)
- **A job's label follows its proposal once you decide.** A background job whose
  proposal was approved and run still said "Ready for your approval" on its page,
  in the Jobs list and in the home page's Today list. The label now says "Done",
  "Failed" or "Not sure it happened" from the proposal's outcomes, or "Rejected",
  "Approved" or "Replaced by a newer proposal", and only a pending proposal shows
  "Ready for your approval" and its Approve button. Today's pill changes colour to
  match, and the job page updates its heading as soon as you approve or reject.
  [#227] (@Vikram739)
- **Agent replies keep their formatting in more cases.** A reply whose lines end
  in a lone carriage return now keeps its line breaks and list items; before,
  its lines ran together. Image syntax such as `![logo](https://...)` shows as a
  link labelled with its alt text, without a stray `!`; an image is never shown.
  Tests now pin the proposal reply from staging, without any asterisks, on the
  chat page, the reopened chat and the Jobs page, and check that your own
  messages and job requests appear exactly as typed. [#229] (@Vikram739)
- **An agent run counts its prompts against its 6,000-token cap.** One background
  run in the evaluation spent 6,677: the agent limited each model call's reply to
  what was left of the run's tokens, but not the prompt sent with it. Before every
  model call the agent now estimates that prompt, on the high side, and gives the
  reply only what the estimate leaves. When the estimated prompt alone would not
  fit, the run stops as having used its whole token budget, and is saved as before.
  The estimate is not a guarantee: if Groq counts a prompt higher, a run can still
  pass the cap by that difference, and then makes no further model call. [#247]
  (@Vikram739)

#### Security

- **Prepare by hand is removed.** It prepared every meeting with the team's own
  Trello, Calendar and storage instead of your connections, and it did not ask you
  to sign in, so a card could land on the team's board instead of yours. Meetings
  are now prepared only through the agent, after you approve, with your own
  accounts. Reported privately by another team in launch feedback.
  [#259](https://github.com/FaizalJnu/OSPSD-TEAM-6/pull/259) (@FaizalJnu)

### Documentation

- Conversation 3 in the discovery notes: Dayana Alejandro Campoverde (Team 1),
  from Prateek's notes. Her team had no dedicated workspace for tasks or meeting
  invites, and she would let the assistant act first and review the result
  afterwards. She is on the same team as Conversation 1, so this adds no new team.
  [#269] (@Vikram739)
- This changelog, and a README that starts with how to use Meeting Prep. The
  getting-started page now says that any Google account can sign in, and what to
  do when Google warns that the app is not verified. [#191] (@FaizalJnu)
- The second discovery conversation (Shini Agarwal, Team 1) in the discovery notes,
  and the product brief updated from both conversations: a new evidence quote, the
  approval test result, and the finding that neither team tracks work in Trello or
  Google Calendar. [#195] (@Vikram739)
- Conversation 2 in the discovery notes: Leon Liu (Team 2), from Faizal's notes. It
  completes the four conversations, and the product brief is updated from all four:
  a new evidence quote, the approval test result, and the finding that Team 2 also
  tracks work on GitHub rather than Trello but schedules with Google Calendar.
  [#235] (@FaizalJnu)
- The design for running the agent in the background (extra credit): a job per
  request that ends with a pending proposal the user approves later, the worker,
  the job routes, the recovery cases and the evaluation plan. Planned, design only.
  [#207] (@Vikram739)
- The game day record: Debasmith broke the sandbox, and Vikram fixed it and rolled
  it back using only the runbook, in about 3.5 and 2.5 minutes. The runbook now
  covers the sandbox, says that `/health` can be ok while a container is down,
  explains a stack variable that never reaches its container because of a
  misspelled key, and shows how to find the sandbox's previous release.
  [#222] (@Vikram739)
- Two open findings of the agent evaluation re-measured with the live model on the
  current prompt, `system_v4`: no wrong weekday next to a date in 5 runs of "What's
  on for my next review?", and no reply describing a proposal it never made in 5
  runs of the "this Thursday" request; both are closed. One new finding stays open:
  1 of the 5 read-only runs asked for meeting details instead of naming the review.
  The evaluation script can now run chosen cases on another prompt under a lower
  token guard, and records weekdays and described proposals both as shown and as
  the model wrote them. The brief records the decision that trusted users do not
  skip approval: every write still needs it. [#245] (@Vikram739)
- The evaluation of running the agent in the background (extra credit), with the
  live model: 18 jobs, 70,656 tokens. Every job ran in under 5 seconds, and every
  approval made exactly one card, one event and one agenda. A full request proposed
  correctly every time, but "prepare my next review" only 1 time in 3. The queue
  started one job about every 63 seconds, missing its one-minute target, and the
  limit of 3 open jobs per user refused 4 of 10 jobs submitted at once. A chat
  message sent while a job ran got "busy". The evaluation script has a new jobs
  phase, and the design marks background jobs as built.
  [#207] (@Vikram739)
- The privacy policy gives a real address and a Slack contact for questions and
  deletion requests. It says that deletion is done by hand on request, and that
  disconnecting or signing out does not delete stored conversations or agendas.
  A new section explains the launch-week storage exposure: a public class storage
  service could list and download user agendas and run records from December 1
  until both of its services were stopped on December 8.
  [#250](https://github.com/FaizalJnu/OSPSD-TEAM-6/pull/250) (@noobui-omen)

## [0.3.0] - 2026-12-04

The first release of Meeting Prep (HW3 Milestone 2), merged to `main` through
[#181] (@noobui-omen).

### Meeting Prep

#### Added

- **Ask the agent.** Describe the meeting in your own words. The agent reads your
  open Trello cards, your upcoming Google Calendar events and your documents, then
  proposes exactly what it will create: a Trello card, a calendar event, and an
  agenda document that links them. Nothing is created until you approve, and
  rejecting creates nothing. [#114], [#116] (@Vikram739), [#121] (@prateeks99)
- **Prepare by hand.** A form runs the fixed review-meeting workflow without the
  agent and shows each step as it finishes. [#110] (@prateeks99)
- **Safe to send twice.** Sending the same meeting again never creates a second
  card or event. It finishes whatever did not finish, or returns the saved result.
  [#112] (@Vikram739), [#119] (@noobui-omen)
- **Sign in with Google.** A session lasts 8 hours. Signing out ends the session on
  the server, not only in your browser. [#124] (@noobui-omen), [#129] (@prateeks99)
- **Your own Calendar and Trello.** Connect Google Calendar [#141] (@noobui-omen)
  and Trello, choosing the board and list for new cards [#154] (@Vikram739). The
  Connections page connects, reconnects and disconnects them [#163] (@prateeks99).
  The agent works only with the accounts you connect, and their tokens are
  encrypted in our database. [#136] (@FaizalJnu)
- **Getting started guide** for new users, from sign-in to disconnecting.
  [#130], [#164] (@prateeks99)
- **The chat keeps your conversation.** Leave the chat and come back to the
  conversation and any proposal still waiting for approval. A finished proposal
  links its Trello card, that day in Google Calendar, and the agenda, which opens
  in the app. The guide explains how to make a Trello board and list. [#189]
  (@prateeks99)
- **Kill switch.** The team can pause new agent runs and every write to your
  accounts without restarting anything. Reading, sign-in and earlier results keep
  working, and the pages say that new requests are paused. [#145] (@Vikram739),
  [#163] (@prateeks99)

#### Security

- The agent treats what it reads (card titles, events, documents) as data, never
  as instructions, and acts only as the signed-in user. Messages over 4,000
  characters are refused, each user has a rate limit, and all users share a capped
  model budget. [#118] (@Vikram739)
- An approval covers one exact proposal. Before every write, retries included, the
  service checks that the approval matches the proposal's content and its user. A
  changed proposal needs a new approval. [#116] (@Vikram739), [#124] (@noobui-omen)
- Tests for expired, revoked and signed-out sessions, restarts, one user reaching
  another's data, and tokens leaking into logs or model prompts. [#132]
  (@prateeks99), [#180] (@noobui-omen)

#### Fixed

Found on staging or reported by other teams before this release.

- A meeting whose start time has passed can still be finished or replayed. It used
  to be refused with `400`. Reported by Team 2. [#144] (@Vikram739)
- A lost Trello response followed by a slow retry no longer creates a second card.
  Reported by Team 2. [#176], [#177] (@Vikram739)
- Connect, Disconnect, Choose a list and Sign out no longer fail in real browsers
  with "This request must come from this site". [#172] (@prateeks99)

### Storage service

#### Added

- Create and Replace at `POST /files` and `PUT /files`, with the form fields `path`
  and `file`: the routes the shared storage contract uses. The shared conformance
  suite now passes 55 of 55 against our routes. [#134] (@FaizalJnu)

#### Deprecated

- `POST /files/{key}` and `PUT /files/{key}`. They still work, so existing callers
  are not affected. Use `POST /files` and `PUT /files`. [#134] (@FaizalJnu)

### Deployment

- Every push to `dev` deploys staging and every push to `main` deploys production:
  https://dsm-staging.packapunch.xyz and https://dsm.packapunch.xyz for Meeting
  Prep, and `ds-dev` and `ds` for the storage service. Each deploy waits until the
  new version is serving, then runs a smoke check against the real providers.
  [#123], [#153], [#155], [#156], [#157] (@specsnerd007), [#126] (@prateeks99)

### Documentation

- Design document [#139] (@FaizalJnu), [#150] (@Vikram739); product brief and
  discovery notes [#173]; agent evaluation [#151]; load test [#169]; deployment
  section [#168] (@Vikram739).
- Controlled failure and recovery record [#167] (@prateeks99).
- Launch readiness record [#175], [#180], [#186] (@noobui-omen); runbook [#187]
  (@specsnerd007).
- Privacy policy, linked from Google's sign-in screen [#184]; Team 1's design
  review recorded in the design document [#185] (@FaizalJnu).

### Other changes

- Product project setup: settings, provider registry, in-memory fakes and database
  migrations [#108] (@FaizalJnu). Version 0.3.0 and `main`'s release history
  [#179] (@noobui-omen).

## [0.2.0] - 2026-11-23

The storage service follows the shared storage contract
([`cloud-storage-api` 0.3.1](https://github.com/Dayana20/ospsd26-cloud-storage)),
and other teams can install it as a library.

### Changed

**Breaking:** clients of 0.1.0 need these changes.

- Routes name the file with `?path=` instead of a key in the URL. The leading `/`
  is optional. [#79] (@FaizalJnu)
- Download moved from `GET /files/{key}` to `GET /files/download?path=`. [#84]
  (@Vikram739)
- Metadata moved from `GET /metadata/{key}` to `GET /files/metadata?path=` and
  returns the shared file model, with a canonical path, UTC timestamps and the
  ETag. [#81] (@noobui-omen)
- Delete moved from `DELETE /files/{key}` to `DELETE /files?path=`. [#79]
  (@FaizalJnu)
- List is `GET /files?path=`. It returns the folder's direct files and folders,
  sorted, with every page fetched. `prefix`, `limit` and `cursor` are gone.
  [#87], [#90] (@prateeks99)
- Errors use the shared shape `{"error": {"code": ..., "message": ...}}`, including
  unknown routes and unsupported methods, which also send an accurate `Allow`
  header. [#70] (@FaizalJnu), [#81] (@noobui-omen)

Create and Replace stay at `POST /files/{key}` and `PUT /files/{key}` in this
release.

### Added

- Move a file with `PATCH /files?path=` and the body `{"new_path": ...}`: a copy,
  then a delete. [#88] (@Vikram739)
- Delete a folder and everything under it. [#83] (@FaizalJnu)
- `GET /health`, which makes no provider call, and `GET /health/provider`, which
  checks the bucket once. [#98] (@FaizalJnu)
- The shared `DocumentStorage` interface, with streaming uploads and downloads.
  [#92] (@noobui-omen)
- Install it as a library without FastAPI or Uvicorn (the HTTP server is the
  `server` extra), and build it from settings with `document_storage_from_env()`.
  [#100] (@FaizalJnu)
- Python 3.12 support. [#101], [#103] (@FaizalJnu)

### Fixed

- A connection dropped in the middle of a download no longer lets a provider SDK
  error escape the storage layer, and the log records the interrupted download
  instead of a `500` the client never received. [#71] (@FaizalJnu)

### Other changes

- The S3 backend refuses a List cursor sent with a different prefix [#74]
  (@prateeks99). The shared conformance suite run [#94] (@prateeks99). The
  refused-credentials provider test uses the new routes [#97] (@FaizalJnu).
- Release merges to `main`: [#29], [#102], [#105], [#106] (@FaizalJnu).

## [0.1.0] - 2026-10-21

Fixes from the review of 0.1.0-rc.1, and Level 5 error handling.

### Changed

- When the provider denies access, every operation returns `403 AccessDenied`
  instead of `502`. Responses no longer include the provider's own error codes, and
  each failed request logs one sanitized JSON line instead of a traceback. [#60]
  (@FaizalJnu)

### Fixed

- Create and Replace work on OCI Object Storage with no extra settings. Newer
  boto3 versions send a checksum encoding that OCI rejects. [#31] (@FaizalJnu)
- A missing bucket is reported as a missing bucket, not as a missing file. [#23]
  (@noobui-omen)
- A malformed List cursor returns `400` instead of `502` on OCI. [#49]
  (@prateeks99)
- A download dropped before its first chunk closes the provider connection. [#21]
  (@Vikram739)
- Provider-test cleanup follows every page, so tests leave no files in the bucket.
  [#47] (@prateeks99)
- The README walkthrough creates its sample files first, so it runs as pasted.
  [#33] (@FaizalJnu)

### Documentation

- The Delete contract [#46] and its bucket checks [#55], and retry advice that
  explains why some `502` responses are temporary [#48] (@prateeks99).

### Other changes

- Tests for building the app [#37], stronger download tests [#51], and provider
  failures that change storage before raising [#53] (@Vikram739). Route and
  connection-failure checks [#66] (@FaizalJnu).
- Second real-provider runs: Metadata [#39] (@Vikram739), Create and Replace [#41]
  (@noobui-omen), List [#62] and Delete [#64] (@prateeks99), Download [#68]
  (@specsnerd007). Fix records [#57] (@FaizalJnu).
- Out-of-date docs and docstrings updated in commit
  [`4920b87`](https://github.com/FaizalJnu/OSPSD-TEAM-6/commit/4920b87) (@FaizalJnu).

## [0.1.0-rc.1] - 2026-10-24

The review release for the October 14 milestone, published late. It points to the
commit reviewed in [#29]. Its
[release notes](https://github.com/FaizalJnu/OSPSD-TEAM-6/releases/tag/v0.1.0-rc.1)
list the known gaps that 0.1.0 fixed.

### Added

- An HTTP service for files on any S3-compatible provider, tested on OCI Object
  Storage: Create, Replace, Download, Metadata, List and Delete. An in-memory
  backend lets you try it without a provider. [#1], [#8] (@specsnerd007)
- Written contracts and tests for Create and Replace [#28] (@specsnerd007),
  Download [#16] (@Vikram739), Metadata [#11] (@noobui-omen) and List [#25]
  (@FaizalJnu).

### Changed

- **Breaking:** invalid input returns `400 InvalidInput` instead of FastAPI's
  `422`. [#13] (@specsnerd007)

### Other changes

- Test foundation [#3] and team workflow docs [#6] (@FaizalJnu). A controllable
  storage fake for tests [#18] and the architecture document [#20] (@Vikram739).

[Unreleased]: https://github.com/FaizalJnu/OSPSD-TEAM-6/compare/v0.5.0...dev
[0.5.0]: https://github.com/FaizalJnu/OSPSD-TEAM-6/compare/v0.4.0...v0.5.0
[0.4.0]: https://github.com/FaizalJnu/OSPSD-TEAM-6/compare/v0.3.0...v0.4.0
[0.3.0]: https://github.com/FaizalJnu/OSPSD-TEAM-6/compare/v0.2.0...v0.3.0
[0.2.0]: https://github.com/FaizalJnu/OSPSD-TEAM-6/compare/v0.1.0...v0.2.0
[0.1.0]: https://github.com/FaizalJnu/OSPSD-TEAM-6/compare/v0.1.0-rc.1...v0.1.0
[0.1.0-rc.1]: https://github.com/FaizalJnu/OSPSD-TEAM-6/releases/tag/v0.1.0-rc.1

[#1]: https://github.com/FaizalJnu/OSPSD-TEAM-6/pull/1
[#3]: https://github.com/FaizalJnu/OSPSD-TEAM-6/pull/3
[#6]: https://github.com/FaizalJnu/OSPSD-TEAM-6/pull/6
[#8]: https://github.com/FaizalJnu/OSPSD-TEAM-6/pull/8
[#11]: https://github.com/FaizalJnu/OSPSD-TEAM-6/pull/11
[#13]: https://github.com/FaizalJnu/OSPSD-TEAM-6/pull/13
[#16]: https://github.com/FaizalJnu/OSPSD-TEAM-6/pull/16
[#18]: https://github.com/FaizalJnu/OSPSD-TEAM-6/pull/18
[#20]: https://github.com/FaizalJnu/OSPSD-TEAM-6/pull/20
[#21]: https://github.com/FaizalJnu/OSPSD-TEAM-6/pull/21
[#23]: https://github.com/FaizalJnu/OSPSD-TEAM-6/pull/23
[#25]: https://github.com/FaizalJnu/OSPSD-TEAM-6/pull/25
[#28]: https://github.com/FaizalJnu/OSPSD-TEAM-6/pull/28
[#29]: https://github.com/FaizalJnu/OSPSD-TEAM-6/pull/29
[#31]: https://github.com/FaizalJnu/OSPSD-TEAM-6/pull/31
[#33]: https://github.com/FaizalJnu/OSPSD-TEAM-6/pull/33
[#37]: https://github.com/FaizalJnu/OSPSD-TEAM-6/pull/37
[#39]: https://github.com/FaizalJnu/OSPSD-TEAM-6/pull/39
[#41]: https://github.com/FaizalJnu/OSPSD-TEAM-6/pull/41
[#46]: https://github.com/FaizalJnu/OSPSD-TEAM-6/pull/46
[#47]: https://github.com/FaizalJnu/OSPSD-TEAM-6/pull/47
[#48]: https://github.com/FaizalJnu/OSPSD-TEAM-6/pull/48
[#49]: https://github.com/FaizalJnu/OSPSD-TEAM-6/pull/49
[#51]: https://github.com/FaizalJnu/OSPSD-TEAM-6/pull/51
[#53]: https://github.com/FaizalJnu/OSPSD-TEAM-6/pull/53
[#55]: https://github.com/FaizalJnu/OSPSD-TEAM-6/pull/55
[#57]: https://github.com/FaizalJnu/OSPSD-TEAM-6/pull/57
[#60]: https://github.com/FaizalJnu/OSPSD-TEAM-6/pull/60
[#62]: https://github.com/FaizalJnu/OSPSD-TEAM-6/pull/62
[#64]: https://github.com/FaizalJnu/OSPSD-TEAM-6/pull/64
[#66]: https://github.com/FaizalJnu/OSPSD-TEAM-6/pull/66
[#68]: https://github.com/FaizalJnu/OSPSD-TEAM-6/pull/68
[#70]: https://github.com/FaizalJnu/OSPSD-TEAM-6/pull/70
[#71]: https://github.com/FaizalJnu/OSPSD-TEAM-6/pull/71
[#74]: https://github.com/FaizalJnu/OSPSD-TEAM-6/pull/74
[#79]: https://github.com/FaizalJnu/OSPSD-TEAM-6/pull/79
[#81]: https://github.com/FaizalJnu/OSPSD-TEAM-6/pull/81
[#83]: https://github.com/FaizalJnu/OSPSD-TEAM-6/pull/83
[#84]: https://github.com/FaizalJnu/OSPSD-TEAM-6/pull/84
[#87]: https://github.com/FaizalJnu/OSPSD-TEAM-6/pull/87
[#88]: https://github.com/FaizalJnu/OSPSD-TEAM-6/pull/88
[#90]: https://github.com/FaizalJnu/OSPSD-TEAM-6/pull/90
[#92]: https://github.com/FaizalJnu/OSPSD-TEAM-6/pull/92
[#94]: https://github.com/FaizalJnu/OSPSD-TEAM-6/pull/94
[#97]: https://github.com/FaizalJnu/OSPSD-TEAM-6/pull/97
[#98]: https://github.com/FaizalJnu/OSPSD-TEAM-6/pull/98
[#100]: https://github.com/FaizalJnu/OSPSD-TEAM-6/pull/100
[#101]: https://github.com/FaizalJnu/OSPSD-TEAM-6/pull/101
[#102]: https://github.com/FaizalJnu/OSPSD-TEAM-6/pull/102
[#103]: https://github.com/FaizalJnu/OSPSD-TEAM-6/pull/103
[#105]: https://github.com/FaizalJnu/OSPSD-TEAM-6/pull/105
[#106]: https://github.com/FaizalJnu/OSPSD-TEAM-6/pull/106
[#108]: https://github.com/FaizalJnu/OSPSD-TEAM-6/pull/108
[#110]: https://github.com/FaizalJnu/OSPSD-TEAM-6/pull/110
[#112]: https://github.com/FaizalJnu/OSPSD-TEAM-6/pull/112
[#114]: https://github.com/FaizalJnu/OSPSD-TEAM-6/pull/114
[#116]: https://github.com/FaizalJnu/OSPSD-TEAM-6/pull/116
[#118]: https://github.com/FaizalJnu/OSPSD-TEAM-6/pull/118
[#119]: https://github.com/FaizalJnu/OSPSD-TEAM-6/pull/119
[#121]: https://github.com/FaizalJnu/OSPSD-TEAM-6/pull/121
[#123]: https://github.com/FaizalJnu/OSPSD-TEAM-6/pull/123
[#124]: https://github.com/FaizalJnu/OSPSD-TEAM-6/pull/124
[#126]: https://github.com/FaizalJnu/OSPSD-TEAM-6/pull/126
[#129]: https://github.com/FaizalJnu/OSPSD-TEAM-6/pull/129
[#130]: https://github.com/FaizalJnu/OSPSD-TEAM-6/pull/130
[#132]: https://github.com/FaizalJnu/OSPSD-TEAM-6/pull/132
[#134]: https://github.com/FaizalJnu/OSPSD-TEAM-6/pull/134
[#136]: https://github.com/FaizalJnu/OSPSD-TEAM-6/pull/136
[#139]: https://github.com/FaizalJnu/OSPSD-TEAM-6/pull/139
[#141]: https://github.com/FaizalJnu/OSPSD-TEAM-6/pull/141
[#144]: https://github.com/FaizalJnu/OSPSD-TEAM-6/pull/144
[#145]: https://github.com/FaizalJnu/OSPSD-TEAM-6/pull/145
[#150]: https://github.com/FaizalJnu/OSPSD-TEAM-6/pull/150
[#151]: https://github.com/FaizalJnu/OSPSD-TEAM-6/pull/151
[#153]: https://github.com/FaizalJnu/OSPSD-TEAM-6/pull/153
[#154]: https://github.com/FaizalJnu/OSPSD-TEAM-6/pull/154
[#155]: https://github.com/FaizalJnu/OSPSD-TEAM-6/pull/155
[#156]: https://github.com/FaizalJnu/OSPSD-TEAM-6/pull/156
[#157]: https://github.com/FaizalJnu/OSPSD-TEAM-6/pull/157
[#163]: https://github.com/FaizalJnu/OSPSD-TEAM-6/pull/163
[#164]: https://github.com/FaizalJnu/OSPSD-TEAM-6/pull/164
[#167]: https://github.com/FaizalJnu/OSPSD-TEAM-6/pull/167
[#168]: https://github.com/FaizalJnu/OSPSD-TEAM-6/pull/168
[#169]: https://github.com/FaizalJnu/OSPSD-TEAM-6/pull/169
[#172]: https://github.com/FaizalJnu/OSPSD-TEAM-6/pull/172
[#173]: https://github.com/FaizalJnu/OSPSD-TEAM-6/pull/173
[#175]: https://github.com/FaizalJnu/OSPSD-TEAM-6/pull/175
[#176]: https://github.com/FaizalJnu/OSPSD-TEAM-6/pull/176
[#177]: https://github.com/FaizalJnu/OSPSD-TEAM-6/pull/177
[#179]: https://github.com/FaizalJnu/OSPSD-TEAM-6/pull/179
[#180]: https://github.com/FaizalJnu/OSPSD-TEAM-6/pull/180
[#181]: https://github.com/FaizalJnu/OSPSD-TEAM-6/pull/181
[#184]: https://github.com/FaizalJnu/OSPSD-TEAM-6/pull/184
[#185]: https://github.com/FaizalJnu/OSPSD-TEAM-6/pull/185
[#186]: https://github.com/FaizalJnu/OSPSD-TEAM-6/pull/186
[#187]: https://github.com/FaizalJnu/OSPSD-TEAM-6/pull/187
[#189]: https://github.com/FaizalJnu/OSPSD-TEAM-6/pull/189
[#191]: https://github.com/FaizalJnu/OSPSD-TEAM-6/pull/191
[#195]: https://github.com/FaizalJnu/OSPSD-TEAM-6/issues/195
[#199]: https://github.com/FaizalJnu/OSPSD-TEAM-6/issues/199
[#207]: https://github.com/FaizalJnu/OSPSD-TEAM-6/issues/207
[#210]: https://github.com/FaizalJnu/OSPSD-TEAM-6/issues/210
[#212]: https://github.com/FaizalJnu/OSPSD-TEAM-6/issues/212
[#215]: https://github.com/FaizalJnu/OSPSD-TEAM-6/issues/215
[#216]: https://github.com/FaizalJnu/OSPSD-TEAM-6/issues/216
[#217]: https://github.com/FaizalJnu/OSPSD-TEAM-6/issues/217
[#219]: https://github.com/FaizalJnu/OSPSD-TEAM-6/issues/219
[#220]: https://github.com/FaizalJnu/OSPSD-TEAM-6/issues/220
[#222]: https://github.com/FaizalJnu/OSPSD-TEAM-6/issues/222
[#227]: https://github.com/FaizalJnu/OSPSD-TEAM-6/issues/227
[#228]: https://github.com/FaizalJnu/OSPSD-TEAM-6/issues/228
[#229]: https://github.com/FaizalJnu/OSPSD-TEAM-6/issues/229
[#235]: https://github.com/FaizalJnu/OSPSD-TEAM-6/issues/235
[#237]: https://github.com/FaizalJnu/OSPSD-TEAM-6/issues/237
[#245]: https://github.com/FaizalJnu/OSPSD-TEAM-6/issues/245
[#246]: https://github.com/FaizalJnu/OSPSD-TEAM-6/issues/246
[#247]: https://github.com/FaizalJnu/OSPSD-TEAM-6/issues/247
[#269]: https://github.com/FaizalJnu/OSPSD-TEAM-6/issues/269
[#288]: https://github.com/FaizalJnu/OSPSD-TEAM-6/issues/288
[#291]: https://github.com/FaizalJnu/OSPSD-TEAM-6/issues/291

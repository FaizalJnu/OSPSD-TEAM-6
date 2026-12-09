# Getting started with Meeting Prep

Meeting Prep gets your weekly or sprint review ready. You ask for the meeting in your
own words. The agent reads your open issues, your calendar and your documents, then
proposes exactly what it will create: a tracker issue, a calendar event, and an agenda
document that links them. **Nothing is created until you approve it.**

It is for student project leads who run a regular review meeting.

## 1. Sign in

1. Open https://dsm.packapunch.xyz in any browser. There is nothing to install.
2. Select **Sign in with Google** at the top right, and choose your Google account.

Any Google account can sign in. Google has not verified Meeting Prep yet, so Google may
say **Google hasn't verified this app**. Select **Advanced**, then the **Go to** link to
continue.

Your sign-in lasts 8 hours. If the page shows **Sign in with Google** again, your
session ended: sign in again. Nothing you prepared is lost.

## 2. Connect your calendar and Trello

Meeting Prep creates the event in **your** Google Calendar and the card on **your** Trello
board, so connect both once. Your documents are stored by Meeting Prep, so storage needs
no connection.

1. Select **Connections** at the top.
2. Under **Google Calendar**, select **Connect**. Choose your Google account and allow
   access to calendar events. You come back to the Connections page, which shows
   **Connected as** your account.
3. Under **Trello**, select **Connect** and allow access. Then select **Choose a list**,
   pick the board and the list where review cards should go, and select **Use this list**.

New to Trello? Make the board and list first, then come back to step 3:

1. Sign in at [trello.com](https://trello.com) with the account you will connect.
2. Select **Create**, then **Create board**. Name it, for example "Team reviews".
3. On the board, select **Add a list** and name it, for example "Review meetings".
4. Back on **Connections**, select **Choose a list** and pick that board and list.

To send cards somewhere else later, select **Choose a list** again.

If Google says **Google hasn't verified this app** when you connect Calendar, select
**Advanced**, then the **Go to** link, as when you signed in. Trello access lasts
30 days. When a connection expires, its card says **Needs attention**: select **Reconnect**.

## 3. Ask the agent

The quickest way is the home page. Select **Home** (or the Meeting Prep logo), type
what you need in **New request**, check the time zone, and select **Ask the agent**.
The chat opens with the agent's answer. The chips above the box show whether Google
Calendar and Trello are connected; select one marked **not connected** or
**needs attention** to fix it. Select a suggestion under the box to start from it.

To let the agent work while you do something else, turn on **Run in the background**
before you ask. The request appears under **Today** with its status, which updates by
itself. Select it to see the result and approve it. **See all jobs** opens the Jobs page.

You can also use the chat directly:

1. Select **Ask the agent**.
2. Check the **Time zone** box. Times you mention are read in that zone.
3. Type what you need and select **Send**. For example:
   * "Prepare Friday's sprint review at 3 pm from our open issues."
   * "Set up the review meeting for next Tuesday, 30 minutes, with the release on the agenda."

While it works, the page says **Working**. This can take up to a minute.

If the agent needs something, such as which day you mean, it asks. Answer in the same box.

You can leave the chat, for example to check **Connections**, and come back: the
conversation and any proposal waiting for you are still there. Select **New conversation**
to start over.

## 4. Check the proposal, then approve or reject it

When the agent is ready, it shows a **Current proposal** card with:

* the meeting title,
* the day and time, with its time offset,
* the agenda items,
* the operation it will run.

Read it. Then:

* **Approve** creates exactly what the card shows: the tracker issue, the calendar
  event and the agenda document.
* **Reject** creates nothing.
* To change something, don't approve. Tell the agent what to change; it shows a new
  **Current proposal** card, and the old one becomes **Replaced by a newer proposal**,
  with no buttons. Only the current card can be approved.

## 5. See what happened

After you approve, the card shows each change:

| You see | It means |
|---|---|
| **Done** | It was created. |
| **Failed** | It was not created. |
| **Not sure** | It may have been created. Check your tracker and calendar before asking again. |

When it is done, the card links to the Trello card, to that day in Google Calendar, and to
the agenda. The Calendar link opens the Google account you connected, so the event is
there even if your browser's default account is another one. Select **Read the agenda**
to see the meeting, its agenda and its links, with times in your time zone.

The card also shows a **Run** code. It is your reference for that meeting: include it if
you report a problem.

If the agent asks you to approve but no **Approve** button appears, nothing is waiting
for approval. Ask it to propose the meeting again, or select **New conversation**.

### Find an agenda later

Select **Agendas** in the menu to reopen agendas from meetings you completed
through an approved proposal. The list is newest first; select **Older agendas**
for earlier meetings. Sign in with the same account that prepared the meeting.
You do not need the old chat or a saved link. A document removed from storage will
still be unavailable when you open its old link. Meetings made by the
shared-account form are not added to anyone's personal history.

## 6. If something goes wrong

The page always says what happened and what to do next. The common cases:

| The page says | What to do |
|---|---|
| This proposal changed since you saw it | Review the newest card in the chat and approve that one. |
| A newer proposal replaced this one | Approve the newer card instead. |
| The approved changes could not be made | Select **Approve again**. Nothing that already exists is created twice. If it says part of it may have happened, check your tracker and calendar first. |
| The agent is busy, or you sent several messages quickly | Wait the time it shows, then send again. |
| The agent stopped without an answer | Send the request again, or ask for less at once. |
| Your session has ended | Sign in with Google and send it again. |
| New requests are paused by the team | The team paused changes for now. Your conversations and proposals are still there; try again later. |
| A connection card says **Needs attention** | Access expired or was revoked. Select **Reconnect** on the Connections page. |
| Access was not granted | On the provider's page, allow access, or select **Connect** again. |

## Prepare a meeting by hand

**Prepare by hand** (also linked at the bottom of the home page) runs the same workflow
without the agent: fill in the title, date,
start and end time, time zone and agenda items (one per line), then select
**Prepare meeting**. The page shows each step: start the run, open the tracker issue,
book the calendar event, save the agenda, finish. Sending the same form again never
creates a second issue or event: it finishes whatever did not finish, or says the
meeting was already prepared.

## Light or dark

Meeting Prep follows your device's light or dark setting. To choose, select the moon or
sun button at the top right. The page remembers your choice in this browser.

## Disconnect a provider

On **Connections**, select **Disconnect** under Google Calendar or Trello. Meeting Prep
removes its access at the provider and stops using that account. Events and cards it
already created stay where they are. Connect again at any time.

## Sign out

Select **Sign out** at the top right. This ends your session on the server, not only in
this browser.

## Report a problem

Open an issue in our repository (during launch week, with the `launch-feedback` label). Say what you tried,
what happened, what you expected, and the run ID if the page showed one. Don't include
passwords or tokens.

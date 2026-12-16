# Meeting Prep privacy policy

Meeting Prep is a student project by Team 6 for the OSPSD Fall 2026 course. It
prepares review meetings from your Trello issues and your Google Calendar. This page
says what it stores, who else receives it, and how to remove it.

Last updated: December 8, 2026.

## What we store and why

| Data | Why | Where it is kept |
|---|---|---|
| Your Google account ID and email address, from sign-in (scopes `openid` and `email`) | To know who you are and keep your data apart from other users' data | Our database (Neon Postgres, US East) |
| A session record: a hash of your session token, never the token itself | To keep you signed in, for up to 8 hours | Our database |
| Your Google Calendar and Trello connections: the connected account, the access granted, encrypted access and refresh tokens, and the Trello list you choose | To read your upcoming events and open issues, and to create the event and card you approve | Our database. Tokens are encrypted, and the key is kept outside the database |
| Your conversations with the agent, its proposals, your approvals, and the outcome of each change | To show you the conversation and its results, and to avoid repeating a change you already made | Our database |
| The agendas you approve, and a record of each run's steps | To save the agenda document and resume a run that failed partway | Our cloud storage (Oracle Cloud Object Storage, US East), under a folder for your account |

Google Calendar access uses the `calendar.events` scope. Meeting Prep reads your
upcoming events and creates only the events you approve. It does not edit or delete
existing events, and it does not invite other people.

## Who else receives it

- **Groq**, our language model provider: your messages to the agent, and the issue
  titles and event details the agent reads while drafting a proposal, are sent to Groq
  to generate the agent's replies. Groq processes them under its own terms.
- **Google and Trello**: the events and cards you approve are created in your own
  accounts.
- **Our hosting providers**, Oracle Cloud and Neon, store the data listed above.

We do not sell your data or use it for advertising.

## Storage exposure during launch week

The product reused a bucket also served by a public class storage service. That
service could list and download user agendas and run records without sign-in. The
files include meeting titles, times, agenda text and provider references. Sign-in
sessions and encrypted provider tokens are stored separately in the database.

The [incident record](https://github.com/FaizalJnu/OSPSD-TEAM-6/blob/dev/product/docs/POSTMORTEM.md)
reports exposure from the first product deploy on December 1 until the services
were stopped on December 7, and again after deployment restarted them. Both public
storage services were stopped on December 8 at 02:02 Eastern; their deployment
workflow was disabled at 02:17. The workflow's disabled state was checked on GitHub.
The service-stop and log observations come from the deployment owner's report.

The retained logs show no requests for user files from outside the team during the
windows they cover. Earlier logs are unavailable, so they cannot establish that no
earlier access occurred. The public storage service stays off until the project ends.
Meeting Prep's files still share that service's storage, and moving them to separate
private storage is [not planned](READINESS.md#follow-up-work-and-decisions) (F1).
Avoid sensitive content in meeting titles, agendas and issue
titles, and contact us below if you want stored data removed.

## Removing your data

- **Disconnect a provider** on the Connections page. For Google Calendar, this revokes
  our access at Google and removes the stored tokens. For Trello, it deletes the token
  at Trello and removes it from our database. Your account and past conversations stay.
- You can also remove Meeting Prep's access from your Google Account (Security,
  Third-party connections) or from your Trello account settings at any time.
- **Sign out** ends your session on our server.
- **To request deletion of your account or stored data**, email **fr2471@nyu.edu**
  from the address you sign in with, or send a direct message to Darsh Shani or
  Faizal Rahman in the OSPSD course Slack. Requests are handled manually;
  disconnecting or signing out does not delete stored conversations or agendas.
  Keep private details out of public GitHub issues.
- When the course project ends (planned for December 16, 2026), we delete the database,
  the stored files, and the app's access to Google and Trello.

## Logs

Our services keep error and security logs. They never contain your tokens or session
credentials.

## Contact

For questions about this policy, email **fr2471@nyu.edu** or send a direct message
to Darsh Shani or Faizal Rahman in the OSPSD course Slack.

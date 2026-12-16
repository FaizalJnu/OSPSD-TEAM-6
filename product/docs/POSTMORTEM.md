# Postmortem: user agendas readable through the storage service

Blameless postmortem for a real launch-week incident, claimed for extra credit in
[MILESTONE_3.md](MILESTONE_3.md#extra-credit-claims).
Written by Debasmith, reviewed by Vikram. Times are Eastern (UTC-5).

## Summary

From the first product deploy (Dec 1) until Dec 7, the agendas and run records that
Meeting Prep saves for each user could be listed and downloaded by anyone on the
internet, without signing in. The product's own API kept users apart correctly, but
the files sat in the same storage bucket that our class storage service
(`ds.packapunch.xyz`, `ds-dev.packapunch.xyz`) serves with no sign-in. We confirmed it
on Dec 7 at 07:35 and stopped both storage service containers about 07:40, but the
storage deploy workflow started them again later that day. They were stopped for good
on Dec 8 at 02:02, and the workflow was turned off at 02:17. The logs we have show no
access from outside the team.

## Impact on users

- **What was exposed:** for each approved review meeting, the agenda document (meeting
  title, time, agenda items, links to the card and calendar event) and the run record
  (step states and provider IDs). No passwords, tokens or session credentials: those
  live in the database, which was never exposed.
- **Whose:** users who approved at least one meeting on staging during launch week. A
  listing on Dec 7 showed at least 3 user folders (it was cut off at 600 characters).
  Production had 1 user and no runs, so it held no files.
- **For how long:** from the first product deploy on Dec 1 until Dec 7 about 07:40
  (about 6 days), and again from Dec 7 11:24 (`ds`) and 13:51 (`ds-dev`) until Dec 8
  02:02, after the deploy workflow restarted them (about 15 more hours).
- **Was anything read:** the logs cover `ds` from Dec 5 19:46 to Dec 8 02:02, and
  `ds-dev` from Dec 6 23:40 to Dec 7 07:40 and from Dec 7 13:51 to Dec 8 02:02. In
  those windows the only requests for `users` came from our own server during the
  check on Dec 7. Earlier logs were lost, because a deploy that changes the image
  recreates the container, and Docker keeps logs only for the container's lifetime.
- **What users were told:** PRIVACY.md had a "Known limitation" notice during launch
  week, asking people not to put anything sensitive in meeting titles or agendas.

## Timeline

| When | What happened |
|---|---|
| HW1 to HW2 | The storage service is built and deployed without sign-in, as the HW1 scope asked, on Faizal's OCI bucket. |
| Dec 1 to 2 | The product is deployed to staging and production. To ship by the deadline, it reuses the same bucket and keys, keeping each user's files under `users/<user ID>/`. |
| Dec 2 | READINESS.md records the risk ("shared bucket exposed through the unauthenticated storage service", owners Debasmith and Darsh, due "before outside-user launch"). PRIVACY.md gets the known-limitation notice. |
| Dec 3, 08:09 | Production isn't ready in time, so the [launch post](https://nyu-cwf8604.slack.com/archives/C0C13TUUZJ5/p1796303391246719) in the course Slack points testers to staging. Outside testers use staging until Dec 6. |
| Dec 6 | A Team 5 tester asks on Slack for their agenda to be deleted. The app has no way to do it. |
| Dec 7, 07:24 | Faizal asks whether the infra work includes isolating the bucket so user A can't see user B's files. |
| Dec 7, 07:29 | Debasmith deletes the tester's 2 files by hand with the S3 CLI. |
| Dec 7, 07:35 | Debasmith checks from the server: `GET https://ds.packapunch.xyz/files?path=users` returns user folders with no sign-in. Exposure confirmed. |
| Dec 7, 07:38 | Storage service logs checked: no outside requests for `users` in the window they cover. |
| Dec 7, about 07:40 | `ds` and `ds-dev` containers stopped by hand. |
| Dec 7, 11:24 | `ds` starts again (same container, so not a new image). Most likely a **Deploy storage service** run: both containers are in one stack, and updating it starts any stopped container in it. |
| Dec 7, 13:51 | Another run (the #231 merge) recreates `ds-dev` with the new image. Both are serving again. |
| Dec 8, 02:02 | Noticed both running again during the postmortem. Both stopped. |
| Dec 8, 02:17 | **Deploy storage service** workflow turned off. `GET /files?path=users` on both hosts now returns 404. |

## Contributing causes

1. **One bucket for two systems with different trust levels.** The storage service
   was meant to be public for grading. The product needed private, per-user storage.
   Reusing the bucket was the fastest way to deploy by the Dec 1 deadline, and a second
   bucket was never set up.
2. **Isolation was tested only through the product's API.** The tests prove user A
   can't reach user B's files through Meeting Prep. Nothing tested the bucket from
   outside the product, although the readiness row asked for "both the public storage
   path and the signed-in API".
3. **The deadline for the fix was tied to a launch that moved.** "Before outside-user
   launch" assumed outside users would come to production. When the launch moved to
   staging, nobody re-checked the gate.
4. **Stopping the containers wasn't enough.** The storage deploy workflow runs on
   every push to `dev` and `main` and updates the whole storage stack, which starts any
   stopped container in it. Nothing told the person who stopped them that a later merge
   would bring them back, so the exposure returned for about 15 hours.
5. **Logs lived only as long as the container.** That is why we can't show what
   happened before Dec 5.
6. **No delete in the product.** A user's deletion request needs someone with bucket
   access, which is how this came to our attention.

## What went well

- A teammate's question led to a confirmed answer within about 10 minutes, using a
  read-only check.
- Stopping the containers took seconds and touched nothing users rely on, and
  checking the container state during this postmortem caught the restart.
- The deletion request was handled the same morning, and only the 2 requested files
  were removed.
- The risk was already written down and disclosed to users. It wasn't hidden; it just
  wasn't closed in time.

## Follow-ups

| Follow-up | Owner | When |
|---|---|---|
| Keep `ds` and `ds-dev` stopped and the storage deploy workflow off. If grading needs the storage service, point it at its own empty bucket first, then turn the workflow back on. | Faizal | Done: both stopped and the workflow off since December 8 |
| Move product files to a dedicated private bucket (one per environment if possible) with a key that can reach only that bucket. | Debasmith, Faizal | Declined December 16. The [decision on #284](https://github.com/FaizalJnu/OSPSD-TEAM-6/issues/284#issuecomment-7784232156) keeps public storage and its workflow off through teardown. Any future grading service needs its own empty bucket. |
| Add a check that the product bucket can't be read from outside the product, and record it in READINESS.md. | Darsh | [December 16 evidence](https://github.com/FaizalJnu/OSPSD-TEAM-6/issues/284#issuecomment-7778513567) from Debasmith. At 11:22 ET anonymous S3 access returned 404 and OCI refused listing. At 11:23 both storage hosts returned 404. These checks used the bucket and host addresses, not the name of a saved file. Signed-in agenda reads succeeded on [staging](STAGING_CHECK.md#account-boundaries). |
| Keep logs beyond a container's lifetime (Loki in the B5 observability stack, or Docker log rotation that survives redeploys). | Debasmith | [F14](READINESS.md#follow-up-work-and-decisions) declined by Debasmith on December 16. #281 added uptime monitoring without persistent logs. |
| Let users delete their own agendas in the app, and add a "Handle a deletion request" section to the runbook until then. | Faizal (API), Prateek (interface), Debasmith (runbook) | Runbook section done: [Handle a deletion request](RUNBOOK.md#handle-a-deletion-request) (#297). Deletion in the app: not planned |
| Update PRIVACY.md: the storage service is stopped, the exposure window, and fill in the contact email. | Darsh | Done in #250 |
| When a container is stopped on purpose, also stop whatever deploys it, and say so in the runbook. | Debasmith | Done: [Stop a container on purpose](RUNBOOK.md#stop-a-container-on-purpose) (#297) |

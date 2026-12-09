# Controlled failure: the calendar step fails, then the same request resumes

What a person sees when one step of scenario 1 fails, recorded for assignment P3 (#160).

> The **Prepare by hand** page used here was removed on 2026-12-09: it prepared every
> meeting with the team's own accounts, even for signed-out visitors. This record shows
> the page as it was at `16b0853`. Meetings are now prepared only through the agent,
> with the signed-in person's own connections.

## Setup

Run on 2026-12-02 at commit `16b0853` (`dev`), locally:

- The real product API (`meeting_prep.api.main:create_app`) with `STORAGE_PROVIDER=team6-s3`
  (the real OCI bucket), `TRACKER_PROVIDER=fake`, and `CALENDAR_PROVIDER=fake-failing`: the
  registry's controlled calendar, which answers every call with a retryable
  `PROVIDER_UNAVAILABLE` (design §3.3).
- The interface pointed at that API, on the **Prepare by hand** page.

## What the person sees

1. **The request.** Sprint 14 review, 12 March 2027, 15:00 to 15:30 New York, two agenda
   items.

   ![The form, filled in](1-form.jpg)

2. **The calendar step fails.** The page says *A connected service could not be reached*,
   explains that booking the calendar event failed and the same request resumes the run, and
   offers **Try again**. The steps show what happened: the run started and the tracker issue
   was opened (Done), the calendar event failed (Failed), and the agenda and finish did not
   run (Not run). The run ID and the tracker issue's ID are shown.

   ![The calendar step fails](2-calendar-fails.jpg)

3. **Try again completes the same run.** The API was restarted with `CALENDAR_PROVIDER=fake`,
   a configuration change only, with no code change. Selecting **Try again** sent the same
   request. The page says *Your review meeting is ready*, every step is Done, and the **run ID
   and tracker issue are the same as before**: the issue was not created twice. The event and
   the agenda path are shown.

   ![Try again completes the same run](3-try-again-completes.jpg)

## Cleanup

The agenda and the run record were deleted from the OCI bucket afterwards. The tracker and
calendar were in-memory fakes.

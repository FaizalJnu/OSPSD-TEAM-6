# Load test on staging (issue #165)

Raw results: [load-test/results.jsonl](load-test/results.jsonl), one JSON line per run,
with every request as a sample. Script: [../scripts/load_test.py](../scripts/load_test.py),
plain Python over httpx2, run from one laptop. Its own logic is tested in
`tests/test_load_test.py` with no network.

## Environment

| | |
|---|---|
| Target | https://dsm-staging.packapunch.xyz (deployed from `dev`) |
| Commit | `16b085371a1a017f9b243d72ee4c1fcea46d3024`, read from `/health` at the start and end of every run |
| Date | 2026-12-02, 19:09 to 19:32 UTC |
| Host | nyc (OCI Ashburn, ARM64), Traefik in front of `m1`, `api` and `web` (see `deploy/PRODUCT.md`) |
| Database | Neon, staging branch |
| Providers | `POST /v1/review-meetings` writes to the Milestone 1 test accounts (S3 bucket, Trello test list, Google Calendar) |

Routes, and the container each one reaches:

| Route | Container | Calls a provider? |
|---|---|---|
| `GET /health` | m1 | no |
| `GET /` (interface page) | web | no |
| `GET /v1/connections` (signed in) | api | no, database only |
| `GET /v1/auth/session` (signed in) | api | no, database only |
| `POST /v1/review-meetings` (burst only) | m1 | yes |

The steady runs send the four GET routes in a fixed 3:2:2:1 mix (health, interface,
connections, session). No run calls the agent, the model, `/health/providers`, or any
route that reads Calendar or Trello.

## Results

Latencies are in milliseconds, measured by the client, nearest-rank percentiles.
Status `0` means no HTTP response arrived (here, always a 60 s client read timeout).

| Run | Started (UTC) | Rate, duration | Requests | p50 | p95 | p99 | Statuses |
|---|---|---|---|---|---|---|---|
| expected | 19:09:20 | 1/s, 120 s | 120 | 17.9 | 50.0 | 147.2 | 200: 120 |
| sustained | 19:17:44 | 5/s, 300 s | 1500 | 17.4 | 49.0 | 107.1 | 200: 1500 |
| burst | 19:23:18 | 41 at once | 41 | 1063.6 | 2073.2 | 2145.4 | 200: 40, 201: 1 |
| failing | 19:27:19 | 5/s, 300 s | 1500 | 23.5 | 24307.6 | 53733.3 | 200: 1400, 0: 100 |

Per route:

| Run | Route | Requests | p50 | p95 | p99 | Statuses |
|---|---|---|---|---|---|---|
| expected | health | 45 | 13.2 | 21.3 | 52.1 | 200: 45 |
| expected | interface | 30 | 17.1 | 71.1 | 100.0 | 200: 30 |
| expected | connections | 30 | 39.7 | 147.2 | 204.7 | 200: 30 |
| expected | session | 15 | 26.2 | 39.5 | 39.5 | 200: 15 |
| sustained | health | 564 | 13.5 | 24.0 | 96.7 | 200: 564 |
| sustained | interface | 375 | 14.7 | 25.8 | 100.8 | 200: 375 |
| sustained | connections | 374 | 43.6 | 58.5 | 275.3 | 200: 374 |
| sustained | session | 187 | 28.7 | 42.1 | 108.7 | 200: 187 |
| burst | review_meetings | 21 | 1882.1 | 2089.4 | 2145.4 | 200: 20, 201: 1 |
| burst | health | 5 | 943.7 | 951.1 | 951.1 | 200: 5 |
| burst | interface | 5 | 842.7 | 870.0 | 870.0 | 200: 5 |
| burst | connections | 5 | 1047.4 | 1063.6 | 1063.6 | 200: 5 |
| burst | session | 5 | 1021.4 | 1047.3 | 1047.3 | 200: 5 |
| failing | health | 564 | 17.7 | 7160.6 | 7240.8 | 200: 564 |
| failing | interface | 375 | 18.8 | 6637.1 | 6735.7 | 200: 375 |
| failing | connections | 374 | 37.1 | 49160.6 | 58460.8 | 200: 307, 0: 67 |
| failing | session | 187 | 25.3 | 49745.9 | 59294.9 | 200: 154, 0: 33 |

The commit was the same at the start and end of every run. Expected, sustained and
burst had no unexpected status and no 5xx.

### Burst: idempotency under concurrency

20 identical copies of one body (title `Load test 20261202T192319`) were sent at the
same moment as 20 mixed GETs, then one more copy after they returned.

- 1 response was `201` (the create), and 20 were `200` with `replayed: true`.
- None was `409 run_in_progress`: the other copies waited for the run's lock and then
  replayed the finished run, which is why their p50 is about 1.9 s.
- All 21 named one run, one Trello issue and one Calendar event. No second issue or
  event was made.

The GETs sent at the same moment took about 1 s, compared with under 50 ms at p95 in
the steady runs, while `m1` worked through the review-meeting requests.

### Failing dependency: `dsm-staging-api` paused

`dsm-staging-api` (the signed-in user API) was paused by hand while the sustained load
ran. `m1` and `web` kept running.

**The 100 "unexpected 5xx" are all status 0.** The script counts a request with no
response as a 5xx. Every one of the 100 is a `ReadTimeout` on `/v1/connections` (67)
or `/v1/auth/session` (33): the request reached Traefik, the paused container never
answered, and the client gave up after its 60 s read timeout (each took 60.0 to 60.4 s).
No route returned an HTTP 5xx, and Traefik did not fail fast with a 502 or 504.

**Why 18 fall outside the marked window.** The window was marked by pressing Enter,
at 61.6 s (paused) and 175.0 s (resumed). The 18 outside it were sent between 52.2 s
and 60.6 s, and each still timed out 60 s later. A request to `api` normally takes
about 40 ms, so the container was already paused at about 52 s, and the pause mark
came about 9 s late. The same lag shows at the other end: the last request to time
out was sent at 105.0 s, so requests sent after about 105 s got their answers within
60 s, which puts the real resume at about 165 s. The real outage was about 52 s to
165 s, about 113 s long, the same length as the marked window. The script's
`recovery_s: 0.0` is measured from the late resume mark, so it is not a real
recovery time. Requests to `api` answered as soon as it resumed, and no error
followed.

**Why `/health` p95 rose to about 7 s with no errors.** `/health` is served by `m1`,
which was not paused. The delay was in the load-test client. Its connection pool holds
at most 100 connections, and every request to the paused `api` held one for up to
60 s. At about 1.9 requests per second to `api`, the pool was full about 53 s into
the pause (at about 105 s), and from then on every new request, `/health` and the
interface page included, waited for a free connection. That wait ended when the
paused requests started returning at about 165 s, which is when the slow `/health`
requests stop (114 of them took over 1 s, all sent between 105.6 s and 165.2 s). They
waited and then succeeded, so they show up as latency, not errors. The interface page
(p95 6.6 s) slowed for the same reason. The server side of `m1` and `web` stayed fast.

What this shows: pausing `api` takes down only the signed-in routes. Health and the
interface keep answering, and `api` serves again as soon as it resumes. But a paused
(not stopped) container makes requests hang until the client times out instead of
failing fast, so a browser waits rather than seeing an error.

## Provider writes not cleaned up

The burst made one real run, `Load test 20261202T192319`: one Trello card on the
staging test list, one Google Calendar event (about 200 days ahead, 30 minutes), and
one agenda file in the staging bucket. They went to the staging test accounts, and the
script did not clean them up. It sends at most 5 review-meeting bodies across all runs
(1 used), and every title starts with "Load test".

On December 16, Debasmith reported that the card had been deleted. At 14:31 ET
he [confirmed](https://github.com/FaizalJnu/OSPSD-TEAM-6/issues/291#issuecomment-7783217726)
that the agenda and run JSON for this load test were gone from the staging
bucket. At 15:06 ET Faizal confirmed in the team chat that the Calendar event
was deleted. The [December 2 browser
test](STAGING_CHECK.md#cleanup) used a different run.

## Limits

- One client on one laptop over the public internet, so latency includes that network
  path. It does not measure server time alone.
- Low rates: 1 and 5 requests per second, and a burst of 41. This does not find the
  saturation point of any container.
- The signed-in routes used one session and one user with no provider connections.
  Routes that call Calendar or Trello for a user return 503 until the connection
  screens are merged, so they were not loaded.
- Review-meetings was loaded only in the burst, with one body. Its provider path was
  not tested under sustained load, to keep real writes to a minimum.
- The pause window was marked by hand, and the marks lagged by about 9 to 10 s (see
  above). Only one container (`api`) was paused, once. The database and providers
  were not made to fail.
- Under the outage, client-side pool exhaustion (100 connections, 60 s timeout)
  inflated latency on routes that were healthy. A client with a shorter timeout or a
  larger pool would show less of this.
- Staging is one replica per service, on the same host as production.

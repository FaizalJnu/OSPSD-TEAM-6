# Meeting prep product

Team 6's HW3 product: a meeting prep agent for student project leads, built on
three shared contracts (document storage, issue tracker, calendar).

This directory is its own uv project, separate from the storage service at the
repository root: Python 3.14 (Team 5's calendar package needs it), its own
`uv.lock`, and its own CI workflow (`.github/workflows/product.yml`). It
installs the storage service from this same commit, by path.

## Set up and check

```bash
cd product
uv sync                                  # install exactly what uv.lock says
uv run pytest                            # fast tests: fakes and SQLite, no network
uv run ruff check --fix . && uv run ruff format .
uv run mypy                              # strict on src/
```

CI also runs the Postgres migration tests (see Tests).

### Agent token budget

The live agent reads `AGENT_TOKENS_PER_MINUTE` (default 7000),
`AGENT_TOKENS_PER_DAY` (180000), and `AGENT_PROVIDER_TOKENS_PER_MINUTE` (8000).
They are shared across users; each run still reserves up to 6000 tokens. The local
minute budget must fit a run and must not exceed the provider quota; the daily
budget must also fit a run. Invalid settings stop startup and name the variable.
Blank settings use the defaults. The deployment stack passes all three to the agent.

The default can admit only about one full scenario-1 turn per minute. The operator
can raise the budget after confirming the account/model quota. Raising a local
setting does not increase the provider's allowance. Provider 429s, remaining-token
feedback, per-user limits and the per-run cap still apply.

## Run the fixed workflow locally

For a local run with all three in-memory providers, start the API from `product/`:

```bash
STORAGE_PROVIDER=fake TRACKER_PROVIDER=fake CALENDAR_PROVIDER=fake \
  DATABASE_URL=sqlite:///dev.sqlite3 PRODUCT_API_KEY=local-demo \
  uv run uvicorn meeting_prep.api.main:create_app --factory
```

`GET /health` reports the running revision from `RELEASE`. Send
`Authorization: Bearer local-demo` to `GET /health/providers` or
`POST /v1/review-meetings`. The POST body contains `title`, `start`, `end`, and
`agenda`. Use a future meeting time with an explicit UTC offset. A completed new
run returns `201`; sending the same request again returns `200` with
`replayed: true`. The fake providers lose their contents when the process stops.

## Signed-in API and agent

Both services use the same `DATABASE_URL` and `PUBLIC_ORIGIN`. Register
`PUBLIC_ORIGIN/v1/auth/callback` and `PUBLIC_ORIGIN/v1/connections/google_calendar/callback`
in the Google Web OAuth client and set
`GOOGLE_SIGNIN_CLIENT_ID` and `GOOGLE_SIGNIN_CLIENT_SECRET` on the API. For
Trello, set `TRELLO_APP_KEY` and `TRELLO_APP_SECRET` from the Meeting Prep Trello
app, and add the scheme, host and port of `PUBLIC_ORIGIN` to the app's Allowed
Origins. Set
`MEETING_API_URL` and the Groq settings on the agent. Apply migrations before
starting either service. Run each service with one worker. Route browser
requests to both services under `PUBLIC_ORIGIN` so the browser can send the
host-only session cookie. Route `/v1/auth/*` and the exact Calendar and Trello
callback paths to the user API on that origin. The interface uses the other
connection routes over the internal network. Keep callback query strings out of
proxy access logs: they carry the Calendar code and the Trello verifier.

```bash
uv run --env-file .env python -m meeting_prep.db upgrade
uv run --env-file .env uvicorn meeting_prep.api.user_api:create_user_app --factory --no-access-log
uv run --env-file .env uvicorn meeting_prep.agent.app:create_live_app --factory --port 8001
```

`USER_PROVIDERS` says where each signed-in user's providers come from:

* `connections`: from the user's own provider connections, stored in the
  `provider_connections` table (migration `0005`). Tokens are encrypted with
  `CONNECTION_TOKEN_KEY`, which stays out of the database. Trello is built from
  `TRELLO_APP_KEY` and the user's own token and chosen list. Team 5's pinned
  Calendar package receives the user's current access token in memory. The API
  renews the token shortly before it expires and persists any replacement refresh
  token. A revoked grant requires the user to connect again.
* `disconnected` (default): documents only.
* `fake`: in-memory providers for tests, separate for each user.

Documents use a dedicated product bucket with `USER_STORAGE_PROVIDER=team6-s3`
and the existing `S3_*` settings, under the user's own prefix. No mode falls
back to the demo's Trello or Calendar test account. A provider the user has not
connected, or that needs reconnecting, returns `503`.

| Endpoint | Request and result |
| --- | --- |
| `GET /v1/auth/sign-in`, `GET /v1/auth/callback` | Google redirect and one-use code exchange. The callback sets the session cookie. |
| `GET /v1/auth/session`, `POST /v1/auth/sign-out` | Read the current identity or revoke the session and return `204`. |
| `GET /v1/connections` | Returns `connections` for the current user with provider, account, status and expiry. |
| `POST /v1/connections/google_calendar/start` | Returns `authorization_url` for the interface to open in the browser. |
| `GET /v1/connections/google_calendar/callback` | Checks the one-use state, connects Calendar and redirects to `/connections`. |
| `DELETE /v1/connections/google_calendar` | Revokes the Calendar grant and removes the connection, returning `204`. |
| `POST /v1/connections/trello/start` | Returns `authorization_url` for the interface to open in the browser. It asks Trello for `read,write` access for `30days`. |
| `GET /v1/connections/trello/callback` | Checks the one-use request token, connects Trello and redirects to `/connections`. The list is not chosen yet. |
| `GET /v1/connections/trello/boards` | Returns `boards`, each with `id` and `name`, read with the user's own token. |
| `GET /v1/connections/trello/boards/{board_id}/lists` | Returns `lists`, each with `id` and `name`. |
| `PUT /v1/connections/trello/list` | Send `board_id` and `list_id`. Saves the list for new cards and returns `connection`, shaped like an entry of `GET /v1/connections`, with `settings` holding `board_id`, `list_id`, `list_name` and `board_name` (the board's name is left out if it is not among the account's open boards). |
| `DELETE /v1/connections/trello` | Deletes the token at Trello and removes the connection, returning `204`. A token Trello already refuses is removed too. |
| `GET /v1/issues/open?limit=10` | Returns `issues` containing `id` and `title`. |
| `GET /v1/calendar/upcoming?days=14` | Returns `events` containing `id`, `title`, `start`, and `end`. |
| `GET /v1/documents?path=/reviews/agenda.md` | Returns the logical `path` and UTF-8 `content`, capped at 32 KiB. |
| `GET /v1/documents/agendas?offset=0` | Session only. Returns up to 25 saved agenda links from the user's completed proposals, newest first, and `next_offset` for older pages. Reads stored outcomes, without a model or provider write. |
| `POST /v1/proposals/{id}/execute` | Send `approval_id` and `proposal_hash`. Returns `outcomes` with the action index, kind, status, and detail. Terminal outcomes are saved for replay. A resumable provider failure leaves the proposal approved for retry. |

Each entry of `connections` has `provider` (`google_calendar` or `trello`),
`account` (the Google email or Trello username), `scopes`, `status`
(`connected` or `needs_attention`), `settings`, `connected_at` and `expires_at`.
`needs_attention` means the grant was revoked or expired: Google refused a
refresh, Trello answered `401`, or the Trello token passed its 30 days. Starting
the same provider's flow again replaces it, and reconnecting the same Trello
account keeps the chosen list.

Connection errors use the usual `{"error": {"code", "message"}}` body:

| Status and code | When |
| --- | --- |
| `400 invalid_connection_state` | The callback's state (Calendar) or request token (Trello) is unknown, expired, already used, or from another user or session. Start again |
| `400 connection_rejected` | The user declined, or the grant lacks the access we asked for |
| `400 invalid_request` | A malformed field, such as a Trello ID that is not 24 hex characters |
| `404 not_connected` | A Trello list picker route before Trello is connected |
| `404 not_found` | The board or list is not visible to this Trello account |
| `409 reconnect_required` | Trello refused the token; the connection is now `needs_attention` |
| `503 provider_unavailable` | The provider could not be reached. A failed disconnect keeps the connection; retry it |

Until the user chooses a list, `GET /v1/issues/open` and
`POST /v1/proposals/{id}/execute` return `503 provider_unavailable` with the
message "Choose a Trello list for new cards in Connections, then try again." A
connection that needs attention gives "Reconnect Trello in Connections, then try
again."

## Background jobs

A signed-in user can submit a request to the agent and close the interface
(DESIGN.md section 12). A worker inside the agent process runs one job at a time,
after any chat run, and the job ends with a pending proposal that the user
approves later with `POST /v1/proposals/{id}/approve`, as in the chat. Set
`JOB_GRANT_KEY` (at least 32 characters, the same value) on the agent and the user
API. Without it, the worker does not start and logs why, and jobs stay queued until
they expire.

These routes are on the agent service, for the signed-in user only; another user's
job is `404`:

| Endpoint | Request and result |
| --- | --- |
| `POST /v1/jobs` | Send `text` (1 to 4,000 characters) and `time_zone` (IANA), with an `Idempotency-Key` header (1 to 64 printable ASCII characters). `202` with a new queued job; `200` with the same job for the same key and request; `409 idempotency_conflict` for the same key with another request; `400 invalid_request`; `429 job_limit` with `Retry-After` (3 open jobs, 20 a day, and a job counts as a message); `503 writes_paused`. |
| `GET /v1/jobs?status=&limit=&cursor=` | Returns `jobs`, newest first, and `next_cursor` (`null` on the last page). `limit` is 1 to 50, default 20. |
| `GET /v1/jobs/{id}` | Returns the job. |
| `POST /v1/jobs/{id}/cancel` | A queued job is `cancelled` at once. A running job stops before its next model or tool call. A finished job is returned unchanged. |

A job has `id`, `status` (`queued`, `running`, `proposed`, `needs_input`, `failed`
or `cancelled`), `text`, `time_zone`, `conversation_id`, `proposal` (`id`,
`proposal_hash` and its current `status`), `reply`, `error` (`code` and `message`),
`attempts`, `created_at`, `started_at` and `finished_at`. A job still queued after
30 minutes fails with `expired`; a job whose worker stopped three times fails with
`worker_lost`.

While a job runs, the agent reads through the user API with the job's read-only
grant instead of a session. `GET /v1/issues/open`, `GET /v1/calendar/upcoming` and
`GET /v1/documents` accept it for that job's user, while that attempt of the job is
running. Every other route refuses it with `401`, `execute` and approval included.

## Kill switch

One setting stops new agent runs and every provider write. It is a row in the
`service_controls` table (migration `0006`) of the shared database, and every
service reads it on each request, so turning it on or off needs no restart and
survives one.

```bash
uv run --env-file .env python -m meeting_prep.kill_switch status
uv run --env-file .env python -m meeting_prep.kill_switch on --reason "why" --by "who"
uv run --env-file .env python -m meeting_prep.kill_switch off --reason "why" --by "who"
```

While it is on, these return `503` with the code `writes_paused`, before any model
or provider call:

* `POST /v1/conversations/{id}/messages`, `POST /v1/proposals/{id}/approve` and
  `POST /v1/jobs` (agent). The job worker also claims no job while it is on; queued
  jobs wait, and expire after 30 minutes.
* `POST /v1/proposals/{id}/execute` (user API)
* `POST /v1/review-meetings` (the Milestone 1 service, which reads it only when
  `DATABASE_URL` is set)

Everything else keeps working: every `GET`, creating a conversation, rejecting a
proposal, sign-in and sign-out, and approving or executing a proposal that already
ran, which returns its saved outcomes. The post-deploy smoke check fails while the
switch is on, because its request is refused.

## Code map

| Path | What it does | Owner |
|---|---|---|
| `src/meeting_prep/config.py` | Reads the shared settings once at startup. `ConfigError` names a bad variable, never its value | Faizal |
| `src/meeting_prep/factories.py` | The implementation registry: builds the storage, tracker and calendar that `*_PROVIDER` name. The only module that imports an implementation package | Faizal |
| `src/meeting_prep/fakes/` | In-memory storage, tracker and calendar that follow their contracts, record calls and fail on request | Faizal |
| `src/meeting_prep/db/` | Database engine, the table base, Alembic migrations. The only package that imports SQLAlchemy | Faizal (setup); each table's owner |
| `src/meeting_prep/kill_switch.py`, `db/control_store.py` | The kill switch: its CLI, and the row every service reads on each request | Vikram |
| `src/meeting_prep/orchestrator.py` | `POST /v1/review-meetings` without the web: step 0 validation, claim, the lease and the 20 s guard, the steps in order, resume, and the response built from the run record. Raises `ReviewMeetingError` with the operation's codes | Vikram |
| `src/meeting_prep/run_record.py` | Pure: the request's run ID, the run record's JSON (design §1.6), the step states, and the lease and resume rules | Vikram |
| `src/meeting_prep/agenda.py` | Pure: the agenda's path and Markdown bytes. The same inputs always give the same bytes | Vikram |
| `src/meeting_prep/adapters/base.py` | `StepError` and the storage, tracker and calendar protocols the orchestrator calls. The adapters implement them | Vikram (interface); Darsh (adapters) |
| `scripts/resolve_run.py` | Records an operator's answer for a run stopped at `outcome_unknown`: `--event-id <id>` or `--no-event` | Vikram |
| `scripts/evaluate_agent.py` | The agent evaluation (`docs/EVALUATION.md`): real-model runs of each case on a fresh database and seeded fakes, resumable, paced and capped at 140,000 tokens; `--dry-run` uses the scripted model. Not run in CI | Vikram |
| `scripts/build_status_page.py`, `scripts/status_page.html` | The public status page: reads production's checks from the monitor and writes one HTML file. `.github/workflows/status-page.yml` runs it. See [the runbook](docs/RUNBOOK.md#status-page) | Faizal |
| `src/meeting_prep/agent/` | The agent: `model.py` (`ModelClient`, `GroqModel` from `GROQ_API_KEY` and `AGENT_MODEL`, and `ScriptedModel` for tests), `tools.py` (tool registry with validated pydantic arguments), `loop.py` (the loop, its limits and stop reasons). Never imports the registry, adapters, orchestrator or fakes; the model, tools and loop import no web framework | Vikram |
| `src/meeting_prep/agent/app.py`, `service.py`, `tools_meeting.py`, `proposals.py`, `api_client.py` | The agent service: its HTTP API, conversations, the meeting tools, proposals and approvals, and the `ApiClient` it reads and executes through. See `docs/agent.md` | Vikram |
| `src/meeting_prep/db/tables/agent.py`, `db/agent_store.py` | The agent's tables (migration `0002`) and their user-scoped queries | Vikram |
| `src/meeting_prep/agent/jobs.py`, `agent/worker.py`, `db/job_store.py`, `api/job_grants.py` | Background agent jobs: types and limits, the worker, the `agent_jobs` table (migration `0007`) and the user API's read-grant check | Vikram |
| `src/meeting_prep/db/tables/connections.py`, `db/connection_store.py` | Provider connections and their one-use authorization challenges (migration `0005`): tokens sealed before writing, queries scoped to one user, refresh one at a time | Faizal |
| `src/meeting_prep/token_cipher.py` | Encrypts provider tokens with `CONNECTION_TOKEN_KEY`; a token copied to another user's row does not open | Faizal |
| `src/meeting_prep/api/providers.py`, `api/provider_tokens.py` | Builds each signed-in user's providers from their own connections, and renews Google access tokens | Faizal |
| `src/meeting_prep/api/connections.py`, `api/trello_oauth.py` | The `/v1/connections` routes: Calendar's OAuth 2.0 flow, and Trello's OAuth 1.0a flow (signed by `oauthlib`) with its list picker | Darsh (Calendar); Vikram (Trello) |
| `tests/test_import_boundary.py` | Who may import what. Read it before adding a package | |

Packages the import rules already expect:

- `adapters/`: one adapter per contract, the only code that sees a contract's
  types and exceptions
- `orchestrator.py`: runs the workflow's fixed steps through the adapters
- `run_record.py` and `agenda.py`: the run record's shape and rules, and the
  agenda document
- `api/`: the API service
- `agent/`: the agent service, which may not import the registry, adapters,
  orchestrator or fakes

If you choose a different name, change the rules in the same pull request.

## Choosing implementations

Startup reads the settings, then builds each vertical once:

```python
from meeting_prep.config import load_settings
from meeting_prep.factories import build_implementations

implementations = build_implementations(load_settings())
```

`implementations.storage` is a `cloud_storage_api.DocumentStorage`,
`implementations.tracker` an `issue_tracker_contract.IssueProvider`, and
`implementations.calendar` a `calendar_contract.CalendarService`.

| Variable | Names | The real one reads |
|---|---|---|
| `STORAGE_PROVIDER` | `team6-s3`, `fake`, `fake-failing` | `S3_ENDPOINT`, `S3_REGION`, `S3_BUCKET`, `S3_ACCESS_KEY`, `S3_SECRET_KEY` |
| `TRACKER_PROVIDER` | `team4-trello`, `fake`, `fake-failing` | `TRELLO_API_KEY`, `TRELLO_TOKEN`, `TRELLO_LIST_ID` |
| `CALENDAR_PROVIDER` | `team5-google`, `fake`, `fake-failing` | `CALENDAR_TOKEN_FILE` |

`.env.example` explains each one. An unknown name, a missing setting, or an
implementation that fails to build stops startup with a message that names the
variable. Nothing falls back to another implementation or to a fake.

`build_implementations` also sets Python's default socket timeout to 30 seconds,
because Team 5's Calendar call has none of its own.

Partner packages are pinned to release tags in `pyproject.toml`: Team 4's Trello
provider (`team-4-issue-tracker-trello-v1.1.0`) and Team 5's Google Calendar
(`team5-calendar-v0.1.0`). Adding an implementation means a pinned dependency
(`uv add`, commit `uv.lock`) and a builder in `factories.py`.

## Fakes

Each fake keeps its data in a public dict (`files`, `issues`, `events`), records
every call in `calls`, and takes planned failures through `failures`:

```python
from calendar_contract import CalendarError, ErrorCode
from meeting_prep.fakes import FakeCalendar

calendar = FakeCalendar()
timeout = CalendarError(ErrorCode.PROVIDER_ERROR, "timed out", retryable=False)

# The next create is refused: nothing is written.
calendar.failures.fail_next("create", timeout)
# Lost response: the next create writes the event, then raises.
calendar.failures.fail_next("create", timeout, applied=True)
# Every call raises, until fail_always(None).
calendar.failures.fail_always(timeout)

calendar.operations_called()  # ["create", ...]
```

The calendar fake passes the calendar contract's conformance suite
(`tests/test_fake_calendar.py`). The storage fake follows the storage
service's path rules.

## Database

`DATABASE_URL` is `sqlite:///dev.sqlite3` locally and the Neon connection string
when deployed (`postgresql://...` and `postgres://...` both work; the driver is
psycopg 3). Create one engine per process with
`meeting_prep.db.create_engine_for(url)`.

To add a table:

1. Define it on `meeting_prep.db.Base` in a module of your own under
   `src/meeting_prep/db/tables/` (for example `conversations.py`). Put the
   queries for it in `meeting_prep/db/` too.
2. Bring a local database to the latest migration, then generate the next one.
   Use the next free number as the revision ID:

   ```bash
   export DATABASE_URL=sqlite:///dev.sqlite3
   uv run python -m meeting_prep.db upgrade
   uv run alembic revision --autogenerate -m "add conversations" --rev-id 0002
   ```

3. Read the generated file in `src/meeting_prep/db/migrations/versions/` and fix
   what autogenerate cannot know, such as renames and data changes.
4. Run `uv run pytest`. `test_the_migrated_schema_matches_the_tables_in_code`
   fails if the tables in code and the migrations disagree.

Two pull requests that each add a migration after the same parent leave two
heads, and `test_there_is_exactly_one_head` fails. The second one to merge
renumbers its revision and points its `down_revision` at the first.

Migrations must run on both SQLite and Postgres. Autogenerate writes batch
operations, which handle SQLite's limited `ALTER TABLE`. A deploy runs
`python -m meeting_prep.db upgrade` before it starts the new release. On Neon,
run it with the direct connection string, not the pooled one.

## Tests

| Command | What runs |
|---|---|
| `uv run pytest` | Fast suite: fakes, registry, import rules, migrations on SQLite. No network, no credentials |
| `TEST_DATABASE_URL=... uv run pytest -m postgres` | The migration tests on Postgres. Each test creates its own schema and drops it |
| `uv run --env-file .env pytest -m provider` | Tests against the real providers |
| `uv run --env-file .env pytest -m provider tests/test_trello_live.py -s` | Connects a real Trello account by hand and checks the token's scope and expiry. Needs `TRELLO_APP_KEY`, `TRELLO_APP_SECRET` and `PUBLIC_ORIGIN=http://127.0.0.1:8080` (skipped without it), with nothing listening on that port |

A disposable Postgres for the second command:

```bash
podman run -d --rm --name meeting-prep-pg -e POSTGRES_PASSWORD=postgres \
  -p 127.0.0.1:55432:5432 docker.io/library/postgres:17
TEST_DATABASE_URL=postgresql://postgres:postgres@127.0.0.1:55432/postgres uv run pytest -m postgres
podman stop meeting-prep-pg
```

(`docker` takes the same arguments.)

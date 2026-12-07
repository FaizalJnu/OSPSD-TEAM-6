# Meeting prep interface

Using the product? Start with [GETTING_STARTED.md](GETTING_STARTED.md).

The web interface for the meeting prep product. A person asks the agent for a
review meeting, from the home page, the chat or the Jobs page, and approves what it
proposes; or runs the review-meeting scenario by hand and sees each step's outcome.
It calls only our API and agent services. It
never calls Trello, Google Calendar, cloud storage, another team's service, or the
database directly. `tests/test_boundary.py` fails if any module imports one of
their libraries.

Built with FastAPI and server-rendered Jinja templates. [htmx](https://htmx.org)
2.0.4 is vendored in `static/` so the page loads no third-party scripts, and the
fonts are self-hosted (see [Look and theme](#look-and-theme)).

## Run it

```bash
cd interface
uv sync

# Without the backend: a built-in fake API answers.
FAKE_API=1 uv run uvicorn --factory meeting_interface.app:app_from_env --port 8080 --reload

# Against a running API service.
PRODUCT_API_KEY=... API_BASE_URL=http://127.0.0.1:8000 uv run uvicorn --factory meeting_interface.app:app_from_env --port 8080
```

Open http://127.0.0.1:8080/dev/sign-in to sign in as `demo@example.com` and land on
the home page (`FAKE_API=1` only). Windows has no time zone database, so add
`--with tzdata` after `uv run` there.

The form by hand is at http://127.0.0.1:8080/prepare. With `FAKE_API=1`, a word in
the meeting title picks the outcome, so each case can be seen by hand:

| Title contains | What happens |
|---|---|
| anything else | every step succeeds |
| `again` | the run was already completed (replayed) |
| `fail` | the calendar is unreachable; Try again resumes the run |
| `unsure` | the calendar may have created the event; no Try again |
| `busy` | another request holds the run; wait about 87 seconds |
| `stuck` | `outcome_unknown`: a team member must check the calendar |
| `down` | the API service cannot be reached |

## Home page

The home page at http://127.0.0.1:8080/ greets the person by the time of day in the
default time zone (America/New_York) and shows chips for Google Calendar, the Trello
list and Storage, from the same `/v1/connections` data as the Connections page: a
green dot when connected, amber with "needs attention" when access expired or was
revoked, and a "not connected" chip that links to `/connections`.

Its **New request** box sends `POST /ask`. Without **Run in the background**, it
starts a conversation and sends the message the way `/chat/messages` does, remembers
the conversation, and moves the browser to `/chat`, where the reply and any proposal
show. With it, it submits a job the way the Jobs page does, with the same
`Idempotency-Key` handling, and the job appears at the top of **Today**. Today lists
up to 5 jobs submitted today, newest first, and refreshes while one waits or runs.
Signed out, the page shows only the greeting and **Sign in with Google**.

## Chat and jobs

The chat at http://127.0.0.1:8080/chat talks to the agent service. With
`FAKE_API=1`, a word in the message picks the outcome:

| Message contains | What happens |
|---|---|
| `prep` | the agent proposes a review meeting; Approve shows the outcome. Send `prep` again and the new card replaces the first |
| `fail` | the agent proposes one whose execution fails; Approve again retries |
| `busy` | the agent is busy; wait about 30 seconds |
| `stop` | the run ends on a limit with no answer |
| anything else | the agent answers with no proposal |

The Jobs page at http://127.0.0.1:8080/jobs runs the agent in the background
(`POST /v1/jobs`). Each submit sends a fresh `Idempotency-Key`, carried in the form
so a double submit is one job. The list and a job's page refresh while a job is
queued or running; a job that ends with a proposal shows the chat's proposal card
and Approve button, and a queued or running job can be cancelled. With
`FAKE_API=1`, each read moves a job one step (queued, running, then its end), and
a word in the request picks the end:

| Request contains | How the job ends |
|---|---|
| `prep` | proposed: Approve shows the outcome |
| `fail` | proposed, and its execution fails |
| `stop` | failed on a run limit |
| anything else | the agent answered; Answer in the chat opens the conversation |

## Settings

| Variable | Default | Meaning |
|---|---|---|
| `API_BASE_URL` | `http://127.0.0.1:8000` | Where the API service runs |
| `PRODUCT_API_KEY` | none, required unless `FAKE_API=1` | The API's key, sent as a Bearer token. It stays on the server and never reaches a page |
| `AGENT_BASE_URL` | `http://127.0.0.1:8001` | Where the agent service runs |
| `PUBLIC_ORIGIN` | none | The origin the browser uses, the same as the API's `PUBLIC_ORIGIN`. Sign-out refuses a POST from any other origin |
| `SESSION_COOKIE` | `__Host-meeting_session` | The API's session cookie. On a loopback HTTP origin the API names it `meeting_session` |
| `API_TIMEOUT_SECONDS` | `180` | How long to wait for one run: it makes several provider calls in a row |
| `FAKE_API` | unset | `1` uses the built-in fake instead of the API |

## Checks

```bash
uv run ruff check . && uv run ruff format --check . && uv run mypy && uv run pytest
```

CI runs the same checks in `.github/workflows/interface.yml`.

## The API it calls

`POST /v1/review-meetings`, as in design §1.4. The interface displays what the
API returns and decides nothing itself.

* The form becomes `{"title", "start", "end", "agenda"}`. The date, times and time
  zone become RFC 3339 times with that zone's offset on that day, and the agenda
  is one item per non-blank line. The API checks every rule.
* A run is `{"status", "run_id", "replayed", "steps": [{"name", "status"}], "issue",
  "event", "agenda", "record"}`. The page says the meeting is ready only when
  `status` is `completed`. A step status other than `ok`, `failed`, `unknown` or
  `pending` is shown as Not sure, never as Done.
* An error is `{"error": {"code", "message", "step", "retryable",
  "may_have_applied"}, "run"}`. Try again appears only when `retryable` is true (or
  for `run_in_progress`, after `Retry-After`), and sends the same form again, which
  resumes the same run.

`src/meeting_interface/models.py` and `api_client.py` are the only places to change
if the shapes change.

## The agent service it calls

The chat and approval screens follow `product/docs/agent.md`. Approve sends the
`proposal_hash` of the card the person saw, so an approval never covers changes
they did not see; the agent service and the API check it. The interface never
approves or executes anything itself. An outcome other than `succeeded` or `failed`
is shown as Not sure, never as Done. Sign-in is not wired yet: until it is, the
agent service answers 401 and the chat says to sign in.

## Sign-in and sign-out

The API runs Google sign-in (`/v1/auth/sign-in`, `/callback`) and sets the session
cookie on the origin the interface and the API share. The interface:

* reads that cookie and asks `GET /v1/auth/session` whom it belongs to, once per
  request, so the page shows "Signed in as ..." or "Sign in with Google";
* forwards it as `Authorization: Bearer <session>` to the agent service, so every
  chat, approval and rejection acts for that person;
* signs out with `POST /sign-out`: it refuses a request whose `Origin` is not
  `PUBLIC_ORIGIN`, revokes the session through `POST /v1/auth/sign-out`, and clears
  the cookie.

A signed-out person sees no message box, and nothing is sent to the agent. The
token never appears in a page or a log line. With `FAKE_API=1`, Sign in goes to
`/dev/sign-in`, which signs in as `demo@example.com` without Google.

## Look and theme

All styles are in `static/app.css` and all scripts are files in `static/`, because the
Content-Security-Policy (`default-src 'self'`) blocks inline styles, inline scripts and
outside files. The page follows the system's light or dark setting until the theme
button in the header is used; `static/theme.js` saves that choice in `localStorage`
and runs in `<head>`, before the page paints. Animations are CSS only and turn off
when the system asks for reduced motion.

The fonts are Inter (body, from the [rsms/inter](https://github.com/rsms/inter) v4.1
release) and Newsreader (headings, from the `@fontsource/newsreader` npm package,
latin subset), both under the SIL Open Font License. They and their licenses are in
`static/fonts/`.

### Caching

Templates link static files with `static_url("app.css")`, which gives
`/static/app.css?v=<hash>`: the first 10 hex characters of the file's sha256,
computed once when the app starts (`static_files.py`). A file that changes in a
deploy gets a new URL, so browsers fetch it without a hard reload. A request whose
`?v=` matches the current hash gets `Cache-Control: public, max-age=31536000,
immutable`. Any other static request (no `?v=`, an old `?v=`, or a font linked from
`app.css`) gets `no-cache`, so the browser revalidates with the ETag and gets a 304
when nothing changed. HTML pages and fragments get `no-store`. A template must never
write a plain `/static/...` link; `tests/test_static_cache.py` checks every page.

## Connections

`/connections` shows Google Calendar and Trello: connected as which account, needs
attention (Reconnect), or not connected (Connect), plus Disconnect. Trello also needs a
list for new cards (board, then list). It calls the API's `/v1/connections` routes with the
session as a Bearer token. Connect sends the browser to the provider's consent page; the
provider returns to the API's callback, which redirects back to `/connections`, or to
`/connections?error=<code>` to show a reason. Every form checks the Origin, and the
Content-Security-Policy's `form-action` allows Google's and Trello's consent pages.
Storage needs no connection.

## Layout

```
src/meeting_interface/
  app.py         Security headers, the form by hand (/prepare, POST /runs), and create_app
  api_client.py  ApiClient protocol and HttpApiClient; every failure becomes ApiError
  models.py      What the API returns: RunResult, Run, Step, StepStatus
  form.py        Form fields to the API body: RFC 3339 times with the zone's offset
  messages.py    Step names, next-step text for each error code, and stop reasons
  home.py        Home page: greeting, connection chips, POST /ask, and Today's jobs
  static_files.py  Content hashes for static links (static_url) and their Cache-Control
  chat.py        Chat, approve and reject routes; meeting_time formatting
  jobs.py        Jobs page: submit, list, follow and cancel background jobs
  session.py     Who is signed in (middleware), sign-out, WebSettings
  connections.py Connections page: connect, reconnect, disconnect, Trello list picker
  connections_client.py, fake_connections.py   The API's /v1/connections routes, and a fake
  auth_client.py, fake_auth.py   The API's /v1/auth routes, and a fake
  agent_client.py, agent_models.py, fake_agent.py   The agent service's client, shapes and fake
  fake_api.py    Scripted API for tests and FAKE_API=1
  config.py      Environment settings
  templates/     base.html (header), home.html, prepare.html (form), chat.html, jobs.html,
                 connections.html, partials/ (today, ask_result, run, exchange, proposal, ...)
  static/        app.css, theme.js, home.js, htmx.min.js (vendored), fonts/ (with licenses)
tests/           One file per behavior: pages, form, outcomes, errors, safety, boundary, API client
```

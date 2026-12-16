# Meeting Prep

Meeting Prep gets your weekly or sprint review ready. Ask for the meeting in your
own words. It reads your open Trello cards, your Google Calendar and your
documents, then proposes the Trello card, the calendar event and the agenda it
will create. Nothing is created until you approve.

**Open it at https://dsm.packapunch.xyz.** It runs in your browser on Windows,
macOS and Linux. There is nothing to download or install.

[Getting started guide](interface/GETTING_STARTED.md) ·
[What's new](CHANGELOG.md) ·
[Status](https://faizaljnu.github.io/OSPSD-TEAM-6/) ·
[Releases](https://github.com/FaizalJnu/OSPSD-TEAM-6/releases) ·
[Report a problem](https://github.com/FaizalJnu/OSPSD-TEAM-6/issues/new/choose)

## Get started

1. Open https://dsm.packapunch.xyz and select **Sign in with Google**.
2. Select **Connections**. Connect Google Calendar, then connect Trello and choose
   the list where review cards should go.
3. Select **Ask the agent** and describe the meeting, for example: "Prepare
   Friday's sprint review at 3 pm from our open issues."
4. Read the proposed changes, then select **Approve** or **Reject**.

Google has not verified Meeting Prep yet, so when you connect Google Calendar,
Google may say **Google hasn't verified this app**. Select **Advanced**, then the
**Go to** link to continue. The [getting started guide](interface/GETTING_STARTED.md)
covers every step and what to do when something goes wrong.

## Install and run

| What you want | Windows | macOS | Linux | How |
| --- | --- | --- | --- | --- |
| Use Meeting Prep | Yes | Yes | Yes | Open https://dsm.packapunch.xyz in a browser |
| Run the storage service | With Docker Desktop | With Docker Desktop | With Docker | [Run it with Docker](#run-it-with-docker) |
| Use the storage service as a Python library | Yes | Yes | Yes | [Add it to your project](#use-the-shared-documentstorage-adapter-in-another-service) |
| Build from source | Yes | Yes | Yes | [Quick start from source](#quick-start-from-source-no-provider-needed) |

[CHANGELOG.md](CHANGELOG.md) lists what changed in each release.

## What's in this repository

| Folder | What it is | Start here |
| --- | --- | --- |
| `product/` | Meeting Prep's API and agent services | [product/README.md](product/README.md) |
| `interface/` | Meeting Prep's web pages | [interface/README.md](interface/README.md) |
| `src/`, `tests/`, `docs/` | The storage service | [Storage service](#storage-service) below |
| `deploy/` | How staging and production are deployed | [deploy/PRODUCT.md](deploy/PRODUCT.md), [deploy/README.md](deploy/README.md) |

Meeting Prep's [design](product/docs/DESIGN.md),
[launch readiness record](product/docs/READINESS.md) and
[controls](product/docs/CONTROLS.md) (who can access what, how changes ship, what is
logged, and which vendors receive user data) are in `product/docs/`.

## Team Members

Team 6, OSPSD Fall 2026.

| Name | GitHub | NetID |
| --- | --- | --- |
| Faizal Rahman | [@faizaljnu](https://github.com/faizaljnu) | fr2471 |
| Debasmith Mandal | [@specsnerd007](https://github.com/specsnerd007) | dm6412 |
| Vikram Markali | [@vikram739](https://github.com/vikram739) | vrm9190 |
| Darsh Shani | [@noobui-omen](https://github.com/noobui-omen) | ds8292 |
| Prateek Saxena | [@prateeks99](https://github.com/prateeks99)| ps5838 |

## Storage service

A self-hostable HTTP API for storing and retrieving files. It works with
S3-compatible storage (tested on OCI Object Storage, AWS S3, and Google Cloud
Storage), so switching providers only requires changing configuration. Meeting
Prep keeps its documents with it. Other services can also use it as a Python
library.

### Run it with Docker

The image `ghcr.io/faizaljnu/ospsd-team-6/storage` is public, so you need Docker
but no account and no copy of this repository. The `main` tag follows the latest
release.

```bash
docker run --rm -p 8000:8000 -e STORAGE_BACKEND=memory ghcr.io/faizaljnu/ospsd-team-6/storage:main
```

Then open http://127.0.0.1:8000/docs. The `memory` backend keeps files in RAM, so
they are lost when the container stops. To use a real bucket, put the settings from
[Connect a real provider](#connect-a-real-provider-oci-object-storage) in a `.env`
file and replace `-e STORAGE_BACKEND=memory` with `--env-file .env`.

The image is built for ARM64 only: Apple Silicon Macs and ARM servers. On an Intel
or AMD computer, add `--platform linux/arm64` after `docker run`. Docker then runs
it through emulation, which is slower. Docker Desktop includes the emulation; on
Linux with Docker Engine,
[install QEMU](https://docs.docker.com/build/building/multi-platform/#install-qemu-manually)
first.

### Requirements

To run from source or use the Python library:

* [uv](https://docs.astral.sh/uv/)
* Python 3.12 or later. Development uses 3.13, pinned in `.python-version`;
  CI also runs the type check and fast tests on 3.12. uv downloads Python if
  it is not installed.
* For a real provider: an S3-compatible bucket and an access key pair

Dependencies are locked in `uv.lock`, which is committed. `uv sync` installs
exactly those versions into `.venv`. CI runs `uv sync --locked`, which fails if
`pyproject.toml` and `uv.lock` disagree. To add or upgrade a dependency, use
`uv add <package>` (or `uv add --dev <package>`) and commit both files.

### Quick start from source (no provider needed)

```bash
git clone https://github.com/FaizalJnu/OSPSD-TEAM-6.git && cd OSPSD-TEAM-6
uv sync
STORAGE_BACKEND=memory uv run uvicorn storage_service.main:create_app --factory --reload
```

Interactive API docs are available at http://127.0.0.1:8000/docs. The `memory`
backend needs no credentials and keeps files in RAM, so they are lost when the
server stops.

### Connect a real provider (OCI Object Storage)

1. Create a private bucket in the OCI Console under
   Storage > Object Storage > Buckets.
2. Note the **namespace** from the bucket's details page, and your
   **region identifier** (for example `us-ashburn-1`).
3. Generate S3 credentials under Profile > your user > **Customer secret keys** >
   Generate secret key. The secret is shown only once, so copy it immediately.
   The access key is listed after the key is created.
4. Make sure that user is allowed to use the bucket. A customer secret key acts
   with the permissions of the user who owns it. Tenancy administrators already
   have access. Any other user needs to be in a group with this policy:

   ```text
   Allow group <group> to read buckets in compartment <compartment> where target.bucket.name = '<bucket>'
   Allow group <group> to manage objects in compartment <compartment> where target.bucket.name = '<bucket>'
   ```

   The service reads, writes, lists, and deletes objects in that one bucket. It
   never creates or deletes buckets.
5. Copy `.env.example` to `.env` and fill in the values:

   ```bash
   cp .env.example .env
   # STORAGE_BACKEND=s3
   # S3_ENDPOINT=https://<namespace>.compat.objectstorage.<region>.oraclecloud.com
   # S3_REGION=<region>
   # S3_BUCKET=<bucket name>
   # S3_ACCESS_KEY=<access key>
   # S3_SECRET_KEY=<secret key>
   ```

6. Start the server with the S3 backend:

   ```bash
   uv run --env-file .env uvicorn storage_service.main:create_app --factory --reload
   ```

AWS S3 and Google Cloud Storage use the same settings with a different
endpoint, region, and keys. See `.env.example` for all available settings, and
[docs/PROVIDERS.md](docs/PROVIDERS.md) for what the team has verified on each
provider.

### Try it

Example requests with curl, run from an empty folder while the server is running.
Expected status codes are in the comments. The first lines create two small sample
files, and the last line removes them along with the downloaded copy.

```bash
B=http://127.0.0.1:8000
printf 'not really a cat' > cat.jpg                         # sample files
printf 'another cat' > other.jpg

curl -F "path=photos/cat.jpg" -F "file=@cat.jpg" $B/files            # create  -> 201
curl -F "path=photos/cat.jpg" -F "file=@cat.jpg" $B/files            # again   -> 409
curl "$B/files/metadata?path=photos/cat.jpg"                         # info    -> 200
curl -o back.jpg "$B/files/download?path=photos/cat.jpg"             # download
cmp cat.jpg back.jpg && echo "identical"
curl "$B/files?path=/photos"                                         # list    -> 200
curl -X PUT -F "path=photos/cat.jpg" -F "file=@other.jpg" $B/files   # replace -> 200
curl -i -X DELETE "$B/files?path=photos/cat.jpg"                     # delete  -> 204
rm cat.jpg other.jpg back.jpg                                        # clean up
```

The same steps in Windows `cmd.exe`:

```bat
set B=http://127.0.0.1:8000
echo not really a cat> cat.jpg
echo another cat> other.jpg

curl.exe -F "path=photos/cat.jpg" -F "file=@cat.jpg" %B%/files            & rem create: 201
curl.exe -F "path=photos/cat.jpg" -F "file=@cat.jpg" %B%/files            & rem again: 409
curl.exe "%B%/files/metadata?path=photos/cat.jpg"                         & rem info: 200
curl.exe -o back.jpg "%B%/files/download?path=photos/cat.jpg"             & rem download
fc /b cat.jpg back.jpg                                                    & rem "no differences"
curl.exe "%B%/files?path=/photos"                                         & rem list
curl.exe -X PUT -F "path=photos/cat.jpg" -F "file=@other.jpg" %B%/files   & rem replace: 200
curl.exe -i -X DELETE "%B%/files?path=photos/cat.jpg"                     & rem delete: 204
del cat.jpg other.jpg back.jpg                                            & rem clean up
```

Add `-i` to any command to show the status code and response headers.

### API

| Method | Path | Description |
|---|---|---|
| `POST` | `/files` | Create a file (form fields `path` and `file`) |
| `PUT` | `/files` | Replace an existing file (same form fields) |
| `GET` | `/files/download?path=` | Download a file (streamed) |
| `DELETE` | `/files?path=` | Delete a file, or a folder and everything under it |
| `PATCH` | `/files?path=` | Move a file (JSON body `{"new_path": ...}`) |
| `GET` | `/files/metadata?path=` | Get file info as JSON |
| `GET` | `/files?path=` | List a folder's direct children |
| `GET` | `/health` | Liveness: `{"status": "ok"}` with no provider call |
| `GET` | `/health/provider` | Provider check: one HeadBucket on the configured bucket |
| `POST`, `PUT` | `/files/{key}` | Deprecated Create and Replace by key: use `/files` |

The key rules, response fields, statuses, and errors are in
[docs/API.md](docs/API.md).

Metadata's complete contract and example are in
[docs/API.md](docs/API.md#metadata); verification is recorded in
[TESTING.md](TESTING.md#metadata).

### Use the shared DocumentStorage adapter in another service

Other services can use our S3 implementation of the shared
[`cloud-storage-api`](https://github.com/Dayana20/ospsd26-cloud-storage) 0.3.1
`DocumentStorage` interface in-process, without running our HTTP service.

Install the package **without** the `server` extra. FastAPI, Uvicorn and
python-multipart are then neither installed nor constrained, so your own web
framework pins are unaffected. Our `[tool.uv.sources]` entries do not carry over
to your project, so declare the `cloud-storage-api` source yourself:

```toml
[project]

requires-python = ">=3.12"

dependencies = ["storage-service", "cloud-storage-api"]

[tool.uv.sources]
storage-service = { git = "https://github.com/FaizalJnu/OSPSD-TEAM-6", tag = "v0.2.0" }
cloud-storage-api = { git = "https://github.com/Dayana20/ospsd26-cloud-storage", subdirectory = "src/cloud_storage_api", rev = "0.3.1" }
```

Pin a release tag. `v0.2.0` is the first release that includes this adapter
builder (issue #99).

```python
from storage_service.wiring import document_storage_from_env

storage = document_storage_from_env()  # reads STORAGE_BACKEND and S3_* from os.environ
info = storage.create("/reports/q3.txt", b"hello")  # raises ConflictError if the path exists

with storage.open_download("/reports/q3.txt") as download:
    print(download.info.size)
    for chunk in download.chunks():
        ...
```

`document_storage_from_env` reads the same settings as the HTTP service:
`STORAGE_BACKEND` (`s3`, or `memory` for tests), the five `S3_*` settings, and
optionally `MAX_UPLOAD_BYTES` (default 1 GiB). See `.env.example`. A missing or
invalid setting raises `storage_service.config.ConfigError`, which names the
setting but never its value. Pass a mapping instead of using the environment:
`document_storage_from_env({"STORAGE_BACKEND": "memory"})`. Operations raise the
shared `cloud_storage_api.errors` types.

### Tests

```bash
uv run pytest                                        # fast tests: no network, no credentials
uv run --env-file .env pytest -m provider            # only the tests that use your real bucket
uv run ruff check . && uv run ruff format --check .  # lint and formatting
uv run mypy                                          # type check (strict on src/)
```

CI runs the lint, format, type, and fast test checks on every pull request,
every push to `main`, and every release tag, and repeats the type and fast test
checks on Python 3.12, the oldest supported version. It also runs a
[security scan](TESTING.md#security-scan-semgrep). All of them must pass before a
merge or a release. CI has no provider credentials, so the `provider` tests
never run there. Run them yourself before a release.

[TESTING.md](TESTING.md) explains how the provider tests are selected and cleaned
up, the test layout and fixtures, and what each operation's tests check.

### Clean up

* Stop the server with Ctrl+C. With the `memory` backend, this also deletes
  every stored file.
* Files uploaded to a real bucket stay there until you delete them, either
  with `curl -X DELETE "$B/files?path=<key>"` or in the OCI Console. The provider
  tests remove their own files. If a test run is interrupted, delete anything
  left under `contract-tests/` or `api-tests/`.
* If the server stops during a large upload, the bucket can keep an unfinished
  multipart upload. Remove it in the OCI Console under the bucket's
  **Multipart uploads**.
* When you no longer need provider access, delete `.env`, then delete the
  customer secret key in the OCI Console (Profile > your user > Customer secret
  keys). Delete the bucket too if it was only for this project. It must be empty
  first.
* `rm -rf .venv` removes the local environment. `uv sync` recreates it.

### Design notes

* **Layers.** The layers, the provider boundary, and how the backend is wired in
  are explained in [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md).
* **No database.** The provider is the single source of truth. S3 already
  stores each object's size, content type, ETag, and modification time, and a
  separate database would be a second copy that can fall out of sync. We plan
  to revisit this if we add search, sharing, or access history.
* **Streaming.** Downloads read from the provider in 1 MiB chunks and are emitted
  through the shared streaming interface in bounded chunks.
  FastAPI saves each upload to a temporary file, which is then sent to the
  provider in 8 MB parts (multipart upload for large files). Memory use stays
  flat regardless of file size. HTTP downloads use `open_download`, never the
  shared interface's explicitly buffered bytes compatibility method.
* **Content type.** The server sets the content type from the key's extension
  and ignores the type sent by the client. Downloads are served as attachments
  with `X-Content-Type-Options: nosniff`.

### Known limitations

* Ambiguous S3 HEAD misses require an extra bucket check and bucket-read
  permissions. See [Bucket checks](docs/API.md#bucket-checks) for error behavior
  and concurrency limitations.
* Uploads are written to a temporary file before being sent to the provider.
  The server needs free temp space equal to the upload size, and the size limit
  is only checked after the upload finishes. On Fedora, `/tmp` is stored in RAM,
  so set `TMPDIR=/var/tmp`. In production, a reverse proxy should limit request
  size.
* Create, replace, and delete first check whether the file exists, then act,
  using two separate provider calls. If two clients write to the same key at
  the same time, both can pass the check and the last write wins.
* A folder delete is not all-or-nothing. If it fails partway, some files are
  gone and others remain, and repeating the request deletes what is left.
* Listings do not include content types, because the S3 list call does not
  return them.
* Backups and redundancy are handled by the storage provider.

## Contributing

- Open an issue using the [bug report](.github/ISSUE_TEMPLATE/bug_report.md) or [feature request](.github/ISSUE_TEMPLATE/feature_request.md) template.
- Link every pull request to an issue and complete the [PR template](.github/pull_request_template.md) checklist.
- Read [AGENTS.md](AGENTS.md) for the code map, architecture rules, and check commands.
- Read [CONTRIBUTING.md](CONTRIBUTING.md) for how the team works: task ownership,
  review and merge rules, versioning, releases, and fixing a bad release.

## License

MIT. See [LICENSE](LICENSE).

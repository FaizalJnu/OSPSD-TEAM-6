# Controls and compliance readiness

The controls that protect Meeting Prep and its users' data, the evidence for each, and
the ones we do not meet yet. It follows the style of a SOC 2 readiness review, but it is
our own assessment from December 15, 2026, with the gaps updated on December 16. Nobody
outside the team has audited it.

**Met** means the control is in place and the evidence shows it. **Partly** means it is in
place with the gap named here or under [Controls we do not meet](#controls-we-do-not-meet).

## Who can access production data

| Control | State | Evidence |
|---|---|---|
| A signed-in user reaches only their own data | Partly: the API enforces it, but saved agendas sit in a shared bucket | [test_user_api.py](../tests/test_user_api.py), [test_security.py](../tests/test_security.py), [postmortem](POSTMORTEM.md) |
| Sessions last 8 hours, sign-out ends them, and the database holds only a hash | Met | [identity_store.py](../src/meeting_prep/db/identity_store.py), [test_security.py](../tests/test_security.py) |
| Users' Google and Trello tokens are encrypted, with the key kept outside the database | Met | [token_cipher.py](../src/meeting_prep/token_cipher.py), [test_connections.py](../tests/test_connections.py) |
| Staging and production are separate | Partly: each has its own database and encryption key, but they share the storage bucket, the model account and the Trello app | [Stack variables](../../deploy/PRODUCT.md#portainer-stack-variables) |
| Few people can sign in to production: the database (Neon), Oracle Cloud, Portainer and the two servers | Met: two people, Faizal Rahman and Debasmith Mandal | Confirmed by Faizal on December 15. The account lists are private |

## How changes are reviewed and deployed

| Control | State | Evidence |
|---|---|---|
| `main`, which deploys production, changes only through a pull request approved by someone else. Nobody can bypass this, force-push or delete it | Met: all 7 pull requests merged into `main` had that approval | [Rule on `main`](https://github.com/FaizalJnu/OSPSD-TEAM-6/rules/24679852) |
| `dev`, which deploys only staging, is reviewed by team agreement, not by a rule. This is deliberate: work is combined and tested there before a release | Partly: 71 of the 97 pull requests merged since November 20 were approved by someone else | [CONTRIBUTING.md](../../CONTRIBUTING.md#branches-and-pull-requests) |
| Lint, types, tests and a security scan run on every pull request, and all must pass before a merge into `main` | Met: required by the rule on `main` since December 15 | [Rule on `main`](https://github.com/FaizalJnu/OSPSD-TEAM-6/rules/24679852), [workflows](../../.github/workflows), [#301](https://github.com/FaizalJnu/OSPSD-TEAM-6/pull/301) |
| The pipeline deploys an identified commit and checks it against the real providers | Met: `/health` reports the running commit | [deploy-product.yml](../../.github/workflows/deploy-product.yml), [production run for v0.4.0](https://github.com/FaizalJnu/OSPSD-TEAM-6/actions/runs/48442719685) |
| A bad release or lost data can be recovered | Met in the sandbox: image rollback and a database restore | [GAME_DAY.md](GAME_DAY.md) |
| The agent changes nothing until the user approves that exact proposal | Met: the approval is tied to a hash of the proposal | [test_user_api.py](../tests/test_user_api.py), [EVALUATION.md](EVALUATION.md) |

## What we log, and for how long

| Record | What it holds | Kept for |
|---|---|---|
| Approvals and outcomes | Who approved which proposal, when, and the result of each change | Until the project is torn down |
| Conversations | The user's messages, the replies and the proposals | Until the user asks us to delete them, or teardown |
| Application logs | Errors and provider failures. Never tokens or sessions. Access logs are off, because sign-in addresses carry one-time codes | Until the next deploy replaces the container |
| Uptime checks | Whether staging and production answered | 30 days ([RUNBOOK.md](RUNBOOK.md#monitoring)) |
| Build and deploy logs | Every CI and deployment run | 90 days (GitHub setting) |
| Database history | Changes, for restoring an earlier state | 6 hours on our Neon plan ([GAME_DAY.md](GAME_DAY.md)) |

## Vendors that receive user data

Users see the same list in the [privacy policy](PRIVACY.md).

| Vendor | What it receives | What its policy says |
|---|---|---|
| Groq (language model) | Messages to the agent, and the issue titles and event details it reads | [Does not retain inference data by default; abuse and reliability logs for up to 30 days](https://console.groq.com/docs/your-data) |
| Neon (database) | Accounts, session hashes, encrypted tokens, conversations, approvals | [Yearly SOC 2 audit, AES-256 encryption at rest](https://neon.com/docs/security/security-overview) |
| Oracle Cloud (storage and servers) | Agendas and run records | [Encryption at rest, always on, with a key Oracle manages](https://docs.oracle.com/en-us/iaas/Content/Object/Tasks/encryption.htm) |
| Google (sign-in and Calendar) | The events a user approves | [API user data policy](https://developers.google.com/terms/api-services-user-data-policy) |
| Atlassian (Trello) | The cards a user approves | [Privacy policy](https://www.atlassian.com/legal/privacy-policy), linked but not assessed |

GitHub, Cloudflare (DNS only) and Discord (uptime alerts) receive no user data from the product.

## Controls we do not meet

Faizal Rahman owns these.

| Gap | What could happen | Next step |
|---|---|---|
| Agendas share a bucket, and one storage key reaches every user's files | A leaked key exposes every agenda. Public access through this bucket already happened once | Accepted until teardown. The public storage service and its deployment have been off since December 8. A private bucket with its own key is not planned ([#284](https://github.com/FaizalJnu/OSPSD-TEAM-6/issues/284)) |
| Application logs are lost on each deploy | We could not rule out access before December 5 in the storage incident | Declined on December 16: not planned before the project ends ([#296](https://github.com/FaizalJnu/OSPSD-TEAM-6/issues/296)) |
| Isolation is checked mostly by automated tests. On the deployed product we checked agendas with two accounts, and that every protected route refuses a request without a valid session | A deployment mistake could go unnoticed, as the bucket did | Accepted until teardown. The [security table](READINESS.md#d5-security-evidence) shows which checks ran where |
| Users cannot delete their own agendas or conversations. We do it by hand | A request could be missed or only partly done | [A written procedure](RUNBOOK.md#handle-a-deletion-request) since December 16. Deletion in the app is not planned before the project ends |
| Write access to the repository is wider than the team. It includes course staff and other reviewers | They could change staging, or give the approval `main` needs | Accepted while the course runs. None of them has opened a pull request |
| Dependencies are not scanned for known vulnerabilities | We could ship a library with a published flaw | None planned before the project ends |
| We have not assessed our use of Groq against Google's rules on sharing Calendar data | We may need to change what the agent sends | None planned before the project ends |
| We have not checked that every admin account uses two-factor sign-in | One stolen password could reach production | Each admin is responsible for their own account |

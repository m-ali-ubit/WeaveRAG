# WeaveRAG

WeaveRAG is a workspace-based document chatbot built from [WeaveRAG_Design.md](WeaveRAG_Design.md). Each client workspace has an administrator, invited members, **one active Google Drive or SharePoint connection**, and **one active AI generation configuration**. Administrators may save multiple AI configurations. Notion is deferred.

Members sign in with Google for Google Drive workspaces or Microsoft for SharePoint workspaces. Joining a workspace does not grant document access: chat checks the member's delegated source permissions before using evidence, before releasing answers, and when reopening history or citations. Administrator credentials are used for ingestion and never substitute for a member's read permission.

The repository includes a working local demo and a client-workspace implementation verified with fixtures. Live integrations require client-owned OAuth registrations and provider credentials; fixture tests do not establish live-account acceptance. Production serving remains gated.

## Run the local demo

Requires Python 3.12+ and Node 22.12+. The Makefile uses the ignored project-local Node runtime in `.tools/bin` when available.

```sh
make setup
make migrate
make api
```

In a second terminal:

```sh
make web
```

Open **http://localhost:5173**. Use `localhost` consistently for origin verification. API documentation is at http://127.0.0.1:8000/docs.

The default `WEAVERAG_MOCK_MODE=true` enables Alice, Bob, and Administrator personas with synthetic documents and local sentence extraction. Alice can access all four sample documents; Bob can access the handbook and purchasing policy; the administrator can access only the handbook. Ask about purchasing, open a citation, revoke your synthetic purchasing permission in Connected sources, then reopen history: the answer and citations become unavailable. Unknown permission checks also fail closed.

Keep this password-free demo on a trusted local machine. Demo chat sends no text to external AI services.

## Configure a client workspace

Run migrations before provisioning. Configure server environment values or an ignored `.env`; never commit real credentials:

| Setting | Purpose |
|---|---|
| `WEAVERAG_MOCK_MODE=false` | Disable persona login, synthetic seeding, and development endpoints |
| `WEAVERAG_DATABASE_URL` | Client database; SQLite for local testing, PostgreSQL for deployment |
| `WEAVERAG_PUBLIC_ORIGIN` | Browser origin, such as `http://localhost:5173`; use HTTPS for deployment |
| `WEAVERAG_ENCRYPTION_KEY` | Persistent Fernet key for purpose-bound credential encryption |
| `WEAVERAG_GOOGLE_CLIENT_ID`, `WEAVERAG_GOOGLE_CLIENT_SECRET` | Google OAuth app registration |
| `WEAVERAG_MICROSOFT_CLIENT_ID`, `WEAVERAG_MICROSOFT_CLIENT_SECRET` | Microsoft OAuth app registration |
| `WEAVERAG_OPENAI_MODELS`, `WEAVERAG_ANTHROPIC_MODELS` | JSON arrays of operator-approved generation model IDs |

Generate an encryption key once and keep it in your secret manager or ignored server environment:

```sh
.venv/bin/python -c 'from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())'
```

Keep the same key across restarts; losing it makes saved credentials unreadable. Register the exact callback URL **`<WEAVERAG_PUBLIC_ORIGIN>/api/v1/oauth/callback`** with the source provider. The browser origin must proxy `/api` to the API, as the local Vite server does.

Google sign-in requests `openid email profile` and `drive.readonly`, with offline access. Microsoft requests `openid profile email offline_access User.Read Files.Read.All Sites.Read.All`; tenant administrator consent may be required. These are delegated scopes. Validate registrations, consent, restricted-scope requirements, and account eligibility with the client's organization before using real documents.

Provision a Google Drive workspace:

```sh
.venv/bin/python -m app.cli provision \
  --name 'Client workspace' \
  --source google_drive \
  --organization example.com \
  --admin-email admin@example.com
```

For SharePoint, use the Microsoft tenant UUID and the administrator's directory object UUID:

```sh
.venv/bin/python -m app.cli provision \
  --name 'Client workspace' \
  --source sharepoint \
  --organization '<tenant-uuid>' \
  --admin-email admin@example.com \
  --directory-subject '<administrator-object-uuid>'
```

For expired initial/source-switch invitations, an operator can reissue an admin link with `.venv/bin/python -m app.cli invite-admin --workspace <workspace-id> --admin-email <email>` (also pass `--directory-subject` for SharePoint). See the [client workspace runbook](docs/runbooks/client-workspaces.md).

Provisioning prints a workspace ID and an initial administrator invitation link. Open the link and sign in with the expected account. Microsoft invitations require the expected directory object ID; an email-like token claim is not used to authorize membership.

The administrator then:

1. Opens Connected source and authorizes the administrator's ingestion connection.
2. Saves root folder IDs: one Google Drive folder ID per line, or one SharePoint `drive-id:item-id` per line.
3. Syncs supported documents within those roots.
4. Saves OpenAI or Anthropic configurations in Models & providers and activates one.
5. Creates invitation links in Members & invitations and shares them with the intended people. The app does not send invitation emails.

Invitation links expire after seven days and are one-time and revocable. Members sign in with the workspace's source provider and supply no API tokens. Removing a member invalidates their sessions and source credentials. The last active administrator cannot be removed.

Changing document source signs everyone out, disables old-source authorization, and makes its dependent answers/citations unavailable. The administrator follows a new acceptance link; members need new invitations and sign-in through the new provider.

## Implemented behavior and current limits

- Workspace-scoped sessions, memberships, invitations, source settings, provider settings, and admin job/audit views.
- Google/Microsoft authorization-code flows with PKCE, state, nonce, signed ID-token validation, organization binding, and encrypted server-side tokens.
- Separate administrator ingestion and member content-read credentials; no administrative document bypass.
- Google Drive/SharePoint adapters for bounded root traversal and full reconciliation, with delegated content-read proofs at query time.
- UTF-8 text/Markdown, Google Docs text exports, extractable PDF text, and DOCX text. Binary parsing runs in a separate resource-limited process; malformed, encrypted, oversized, empty, or unsupported formats are rejected/skipped. OCR and advanced spreadsheet/presentation parsing are not implemented.
- Multiple encrypted, write-only OpenAI/Anthropic configurations; atomic one-provider activation, key rotation/deletion, fixed provider endpoints, approved models, and request configuration snapshots.
- OpenAI Responses and Anthropic Messages generation with structured answer/citation validation and no automatic provider fallback.
- Identifier-first retrieval, fresh pre-generation/pre-release checks, full evidence lineage including uncited context, and rechecks for history/citations/feedback/completed SSE replay.
- Private conversations, idempotent requests, cancellation, buffered answers, CSRF/origin checks, safe errors, OpenAPI-generated frontend types, and mobile administration/chat screens.

Retrieval currently uses local lexical ranking and deterministic text chunks. Generation-provider switching does not implement embeddings or pgvector hybrid search. Current live-source sync uses bounded full reconciliation; scheduled incremental change feeds, production request leases, usage budgets, retention, backup/restore acceptance, account/model validation, and real-tenant permission coverage remain milestones. PDF/DOCX subprocess resource limits are not a complete hostile-parser sandbox.

Configured credentials and models are not a guarantee of account access; provider failures return safe errors. Real source/protection/group/guest/revocation tests and generation calls must pass with operator-supplied accounts before production is enabled. Content already delivered cannot be recalled after permission revocation.

## Verify

```sh
make test
make types
```

With the API running, run browser tests:

```sh
cd frontend
npx playwright install chromium
npm test
```

With the repository-local Node/browser runtimes:

```sh
PATH="$PWD/.tools/bin:$PATH" PLAYWRIGHT_BROWSERS_PATH="$PWD/.tools/playwright" npm test --prefix frontend
```

Tests cover existing permission boundaries plus workspace isolation, invitation lifecycle, OAuth replay/PKCE/ID-token rejection, source switching, delegated-token reads, provider secret/activation behavior, migration preservation, parser bounds, and source-specific sign-in screens. The current suite passed 94 backend and 34 browser tests, plus PostgreSQL migration/concurrency checks. Recorded results are in [verification](docs/verification.md); live vendor acceptance is tracked separately in [implementation status](docs/implementation-status.md).

## Docker development stack

Frontend/proxy, FastAPI API, PostgreSQL/pgvector, Redis, worker, scheduler, and migrations run in containers:

```sh
make docker-up
make docker-smoke
```

Open http://localhost:8080. The default Compose configuration runs the synthetic demo. Client-mode OAuth/encryption settings must be passed to the API and relevant worker processes before live use. `make docker-down` retains database data. See the [Docker runbook](docs/runbooks/docker.md) for health, rebuilds, logs, persistence, and host access from the Flatpak shell.

## Architecture and implementation records

The backend uses routers for HTTP, operations for workflows, ports/models for contracts, database repositories for persistence, and adapters for source/provider APIs. [ADR-012](docs/adr/012-backend-clean-architecture.md) records the backend architecture. React uses session/workspace/chat/citation hooks and lazy administration pages; [ADR-013](docs/adr/013-frontend-react-refactor.md) records its architecture.

The refined feature is specified in the [workspace design](docs/superpowers/specs/2026-10-09-client-workspace-design.md) and [implementation plan](docs/superpowers/plans/2026-10-09-client-workspace.md). The project-local [FastAPI](.agents/skills/fastapi/SKILL.md), [Clean Architecture](.agents/skills/clean-architecture/SKILL.md), [React](.agents/skills/react-best-practices/SKILL.md), and [UI/UX](.agents/skills/ui-ux-pro-max/SKILL.md) skills guide implementation. An independent code review and permission tests are separate from a Codex Security scan; no completed security-plugin scan is claimed.

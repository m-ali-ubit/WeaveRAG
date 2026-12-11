# Verification record

Date: 2026-10-08
Scope: development foundation; synthetic data only

| Check | Result |
|---|---|
| Backend pytest | 61 passed after backend refactor |
| Ruff with repository config | Passed |
| React/TypeScript production build | Passed |
| Browser workflows | 4 passed: chat/citation/revocation/history; Bob isolation/source gates; administrator sync/activity; mobile composer |
| Alembic initial upgrade | Passed against SQLite |
| Alembic metadata drift check | No new upgrade operations |
| Python dependency compatibility | No broken requirements |
| npm dependency audit | Zero reported vulnerabilities at verification time |
| Rendered UI | Desktop and mobile screenshots inspected; clipped mobile send control corrected |

The backend suite includes framework/persistence import boundaries, explicit container injection, database-free session/grant/chat operations, nonblocking repository calls, eighteen real local-authority mutations during external checks, cancellation during paused generation, enqueue/deletion/lineage rollback, generation-aware reconnect enqueue, native SSE wire JSON, outbox publish failure/redelivery, namespace collisions, unknown/timeout access, pre-provider and pre-release revocation, idempotency and cancellation, old-grant disconnect/reconnect, all supplied evidence including uncited context, invalid citation IDs, owner-only history/citations/SSE, CSRF/origin checks, purpose-bound encryption, deletion, deterministic chunking, durable enqueue, redelivery, and stale-worker generation checks.

Browser tests run against the actual local FastAPI process and Vite proxy, not intercepted success fixtures. Persona permission setup waits for completed login and verifies fixture mutation responses. Synthetic source tests do not establish permission correctness for Google, Microsoft, or Notion.

One upstream warning is present: current Starlette deprecates its httpx-based TestClient path. Tests pass; a future test-client dependency migration can remove this warning.

Not exercised at this earlier foundation check: PostgreSQL/pgvector and Redis integration, Docker build/start (later verified below), real OIDC/OAuth, real source/API accounts, actual AI generation or embeddings, PDF/DOCX parsing, retrieval/grounding benchmarks, budgets/load, backups/restore, external CI, TLS, production acceptance, and external security-plugin scans. Do not infer those from successful local tests.

Review artifacts: [desktop workspace](screenshots/workspace.png), [source settings](screenshots/sources.png), [mobile workspace](screenshots/mobile.png).

## Backend architecture refactor verification

Date: 2026-10-08

- `make test`: 61 backend tests passed; Ruff passed; TypeScript/Vite production build passed.
- `make types`: actual OpenAPI and TypeScript schema generation passed.
- Compatibility comparison against the saved pre-refactor schema: all 26 paths, methods, operation IDs, input/output JSON schemas, and non-SSE response definitions unchanged. Native SSE is now documented with its event schema and only its actual media type.
- Alembic initial upgrade and metadata drift check passed against a disposable SQLite database; no new upgrade operations. No mapped schema change.
- `pip check`: no broken requirements; Asyncer 0.0.18 and its dependencies pinned.
- Four browser workflows passed against the actual refactored API and Vite proxy, using a disposable demo database.
- Fresh whole-change reviewer independently ran the then-current 35-test suite and found no demonstrated runtime regression. Its two Important findings were acceptance-test gaps: complete real-predicate mutation coverage and transaction/race tests. Both were addressed; final suite is 61 tests.
- Minor follow-up: narrow the aggregate RAG Protocol into per-consumer interfaces.

The fresh review is code review, not a Codex Security plugin scan. The plugin's required scan tools remained unavailable. At this backend-refactor checkpoint, PostgreSQL/Redis integration and Docker were unverified (later smoke-tested below). Real identity/connector/provider accounts, distributed recovery, and production acceptance remain unverified.

## Frontend React refactor verification

Date: 2026-10-09

- `make test`: 61 backend tests passed; Ruff passed; TypeScript/Vite production build passed. The existing Starlette TestClient deprecation warning remains.
- `make types`: OpenAPI and TypeScript generation passed; generated definitions remain authoritative.
- Browser acceptance: 22 passed, comprising four real-backend workflows plus eighteen intercepted lifecycle/error scenarios. Fixtures deliberately control response timing; they supplement actual API workflows rather than establish backend authorization correctness.
- Coverage includes session failures, duplicate login/send, stale history/citations, independent sidebar/source reloads, cancellation in both completion orders, persona isolation, old-session workflow termination, draft retention, page unmount, malformed successful HTTP/SSE data, lazy module failure, and closing pending citation evidence.
- Independent whole-change review found two Important defects: late cancellation clearing a newer stream and malformed successful JSON crashing React. Both were reproduced by failing tests and corrected. The minor pending-citation feedback issue was also addressed with a loading dialog and close-before-response coverage.
- Desktop (1440 × 1000) and mobile (390 × 844) captures inspected; existing layout and visible composer controls preserved. Stylesheets are unchanged.
- Measured initial JavaScript: 254.03 kB / 79.92 kB gzip, compared with 252.05 / 78.47 before the refactor. Optional chunks: sources 5.10 / 2.02, providers 2.45 / 1.08, activity 2.34 / 0.89, shared icon 0.35 / 0.24 kB. CSS remains 21.26 / 5.46 kB. No runtime performance improvement or initial bundle reduction is claimed.

Changes remain uncommitted on the existing refactor branch because Git author identity is unset. The saved filesystem baseline supplied the review comparison. This review is not a formal Codex Security scan; required plugin scan tools remain unavailable. Production and external integration limits above still apply.

## Dockerization verification

Date: 2026-10-09

- Official standalone Docker Compose v2.39.4: configuration parsing/normalization passed. Seven services, isolated service ports, memory limits, read-only application roots, and the successful-migration gate checked.
- Hadolint v2.12.0: both Dockerfiles passed.
- Credential initialization tested in a disposable directory: generated 48-character hex password, mode 0600, and repeat setup preserved the file.
- Backend suite: 63 passed, including smoke-checker success/failure tests proving the checker waits for queued jobs and rejects failed jobs without using the synchronous demo shortcut. Ruff and TypeScript/Vite production build passed.
- Fresh read-only Docker review: no Critical/Important configuration defects found. Python build backend constrained; smoke reader consumes SSE incrementally. Version tags remain mutable, and the fast demo does not prove proxy streaming timing guarantees.
- `make docker-up` initially could not start: the Docker executable was hidden by the Flatpak editor environment. Follow-up confirmed host Docker Engine 29.8.2 and Compose v5.6.0 through `flatpak-spawn --host`; live acceptance resumed. Both application images built successfully on the host engine. Six long-running services are healthy and Alembic exited 0. Real-stack smoke checks passed before and after API container replacement, including PostgreSQL, queued beat → Redis → worker completion, nginx/SSE, login and citation reads. Four original browser workflows also passed against the built frontend on port 8080. Live startup exposed an unquoted comma in a tmpfs YAML entry; quoting the mount corrected it. Trivy image scans and external CI remain unverified; no scan/CI pass is claimed.

See the [Docker runbook](runbooks/docker.md). The Compose stack completes the container configuration for all services; it does not lift the production identity/source/provider gate. No formal Codex Security scan is claimed.

## UI/UX polish verification

Date: 2026-10-09

- UI/UX Pro Max targeted guidance and React best practices applied, preserving the green visual design.
- 25 source lifecycle/UI tests passed; 11 Docker UI/workflow tests passed (seven shared UI scenarios plus four actual backend workflows). Total distinct coverage: 29 browser tests.
- `make test`: 63 backend tests, Ruff and TypeScript/Vite build passed.
- Contrast samples improved from roughly 3.2–3.7:1 to 6.0–6.23:1; mobile input is 16px and primary controls 44px. Samples do not establish comprehensive accessibility compliance.
- Responsive tests cover 320/390/768/1440 widths, long drafts, skip link, current navigation state, fresh mobile history, keyboard containment/Escape/focus restoration, and closure when changing to desktop.
- Independent review focus-ring defect and acceptance-test focus-loop defect corrected. Desktop/mobile/history/source screenshots inspected.
- Docker frontend rebuilt and served on port 8080. Initial JS 256.86 kB / 80.69 gzip; CSS 28.25 / 6.79 kB. No runtime performance gain claimed.

See the [UI review and screenshots](ui-ux-review-2026-10-09.md). Run built frontend/workflow acceptance with `npm run test:docker --prefix frontend` while the stack is running.

## Client-workspace implementation verification

Date: 2026-10-09

- Baseline: 63 backend tests passed before workspace changes.
- Final backend suite: 94 tests passed. Ruff and TypeScript/Vite build passed; OpenAPI and frontend types regenerated.
- Full browser suite: 34 passed in 21.9 seconds, using an isolated migrated SQLite API managed in the same test execution. Coverage includes the existing permission/lifecycle/mobile scenarios plus Google/Microsoft login presentation, member administration restrictions, copyable invitation creation, write-only provider keys, and activation.
- Fixture client workflow: operator provision → initial admin invitation/sign-in → source authorization/roots/sync → provider configuration/activation → member invitation/sign-in → admin-only budget denied without title/content leakage. Vendor identity/token exchange and document responses were fixtures, not real accounts.
- OAuth: signed RSA ID tokens, nonce/audience/signature rejection, browser-bound PKCE, expiry/source generation/replay, callback invitation workspace binding, and query-secret log redaction.
- Sources: delegated member token use, denied content, root escape/type validation, bounded redirects without token forwarding, source-switch invalidation, and malformed/isolated DOCX/PDF parser cases.
- Providers: write-only encrypted keys, admin guards, one active configuration, credential deletion, fixed Responses/Messages contract fixtures, structured output validation, and no fallback on provider failure.
- SQLite migration: an existing populated foundation retained user workspace ownership, sessions, connection pointer, and private conversation data; foreign-key check passed.
- PostgreSQL 17/pgvector 0.8.0: populated migration, concurrent provider activation preserving one selection, rollback of source switching when recovery invitation insertion failed, and rejection of a removed admin's stale principal. The temporary test container was removed afterward.
- Independent read-only whole-change review reported two Important races. `test_removed_admin_cannot_complete_a_previously_authenticated_write` and `test_switch_and_recovery_invitation_commit_atomically` failed before fixes and passed afterward. Root validation and post-logout sign-in transport defects were also reproduced and corrected.
- Initial JavaScript: 248.46 kB / 77.80 kB gzip; CSS 28.94 / 6.94 kB. No measured runtime latency/capacity claim is made.

Live Google/Microsoft registrations, actual permission revocation/group/guest/protection cases, real AI accounts, vendor refresh rotation, scheduled incremental source sync, and production operations remain unaccepted. Production startup stays gated. Manual source reconciliation, configured-but-not-vendor-verified provider settings, and resource-limited parsing are explicit limits, not completed production hardening.

Changes remain uncommitted because Git author identity is unset and most application files already existed untracked. Existing staged work was preserved. No formal Codex Security plugin scan is claimed.

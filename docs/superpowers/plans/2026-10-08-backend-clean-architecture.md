# Backend Clean Architecture Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:executing-plans for native execution, or superpowers:subagent-driven-development if selected. Track each step below.

**Goal:** Refactor the complete WeaveRAG backend into testable operations, explicit persistence ports, thin FastAPI routers, and nonblocking async orchestration.

**Architecture:** Consumer-owned Protocols and typed snapshots separate operations from SQLAlchemy. Repositories own complete transactions; routers adapt HTTP; composition.py wires collaborators for API and Celery. Preserve fresh authorization and current public contracts.

**Tech Stack:** Python 3.13, FastAPI 0.143.0, Pydantic, SQLAlchemy, Alembic, Celery, pytest, Ruff, React/TypeScript, Playwright; pin Asyncer for persistence offloading.

**Spec:** `docs/superpowers/specs/2026-10-08-backend-clean-architecture-design.md`

## Global Constraints

- Operations import ports and shared models, never FastAPI, SQLAlchemy, Celery, db, or composition.
- Routers receive operations through Annotated dependencies and never execute SQL.
- Each repository call creates, uses, and closes its own session on one thread. No ORM object/session crosses await points.
- Preserve paths, methods, successful status codes, public schemas, cookies, safe errors, and named SSE payloads.
- Preserve app.main:app, app.jobs.celery, mapped schema, one canonical Base, and migration identities.
- Preserve development-only serving, synthetic connectors, extractive generation, and lexical retrieval limits.
- Preserve identifier-only discovery, fresh authorization gates, and all supplied evidence lineage.
- Keep conditional request completion and multi-row mutations atomic.
- No production integration/deployment or security-plugin scan claims belong to this refactor.
- Git author identity is unset; never invent it or commit unrelated untracked user files.

## Review Focus

1. Permission/revision changes during external checks: identical complete local predicates before and after await.
2. Cancellation racing completion: no message or dependencies written for cancelled requests.
3. Failure halfway through enqueue or lineage writes: entire transaction rolls back.
4. Native SSE heartbeat comments/frame boundaries: compatible named events/JSON and no private intermediate disclosure.
5. Reconnect with an old pending sync: new generation gets a usable job; old redelivery cancels.

## Task 1: Contracts and canonical persistence

**Files:** Create `backend/app/models/{identity,rag,jobs,errors,api}.py`, `backend/app/ports/{identity,conversations,grants,rag,ingestion,providers}.py`, `backend/app/db/{database,models}.py`, package initializers, and `backend/tests/test_architecture.py`. Update compatibility exports in `app/{persistence,domain,api_models}.py` and `backend/migrations/env.py`.

**Interfaces:** Frozen Principal, Candidate, RequestSnapshot, AuthorizationSnapshot, ChunkSnapshot, DependencySnapshot, and OutboxEvent records; retain current validated Answer/Evidence and public model fields. One canonical Base and `database(url: str)` factory. Capability-specific Protocols define the methods listed in subsequent tasks.

- [x] Add failing canonical-package and import-boundary tests: operations/ports/models have no framework/database imports; routers have no ORM imports or SQL; old/canonical Base identities match.
- [x] Run `.venv/bin/pytest backend/tests/test_architecture.py -q` and verify missing-boundary failures.
- [x] Move schema/models without changing columns, tables, constraints, or metadata; add explicit compatibility exports and typed records/ports.
- [x] Run architecture checks and existing backend tests. Verify Alembic imports canonical metadata.

## Task 2: Sessions, HTTP boundaries, and health

**Files:** Create `app/db/identity.py`, `app/operations/sessions.py`, `app/adapters/secrets.py`, `app/routers/{dependencies,sessions,health,errors,middleware}.py`, and `backend/tests/test_session_operations.py`. Update `app/security.py` exports.

**Interfaces:** IdentityRepository supplies `load_session_identity(token_hash: str) -> SessionIdentity | None`, `create_session(session: NewSession, audit: AuditRecord) -> None`, `delete_session(token_hash: str) -> None`, and `check_ready() -> None`. SessionOperations supplies `login(subject: str) -> LoginResult`, `authenticate(token: str, csrf: str, mutation: bool) -> Principal`, `require_admin(principal: Principal) -> Principal`, `session(token: str) -> SessionView`, and `logout(token: str) -> None`. Inject clock/token generation.

- [x] Write stub-based expiry, inactive identity, CSRF, administrator, login audit, and logout tests; run and verify missing-operation failures.
- [x] Implement synchronous identity persistence and framework-free rules. HTTP adapters alone read headers/cookies and map typed errors.
- [x] Extract middleware/error handlers and health/session routers using Annotated aliases and router-level prefixes/tags; preserve safe errors and cookie policy.
- [x] Run session unit tests and existing security tests; verify schemas and rejected-input suppression.

## Task 3: Grants, catalogs, administration, and sync lifecycle

**Files:** Create `app/db/{grants,ingestion,outbox}.py`, `app/operations/{grants,catalog,ingestion,outbox}.py`, `app/routers/{grants,catalog,admin,demo}.py`, and `backend/tests/test_grant_operations.py`; extend `backend/tests/test_ingestion.py`.

**Interfaces:** GrantRepository returns owner-scoped snapshots and performs atomic mutations/audits. `enqueue_sync_with_outbox(owner_id: str, grant_id: str) -> SyncResult` deduplicates by grant generation. `reconcile_job(job_id: str, fixtures: tuple[FixtureDocument, ...]) -> None` owns atomic revision/chunk/job writes. OutboxRepository provides `pending_events(limit: int) -> list[OutboxEvent]` and `mark_dispatched(event_id: str) -> None`; operations accept a publish callable.

- [x] Add reconnect regression: old enqueue, disconnect/reconnect, new enqueue; assert distinct jobs, old cancellation, new completion, and one outbox per job. Run and verify failure on old code.
- [x] Add same-generation deduplication, ownership/inactive selection, and enqueue rollback tests; verify failures before implementing missing operations.
- [x] Extract operations/repositories; keep deterministic chunking, namespace identity, independent permission authority, and revision atomicity. Move fixture definitions into the synthetic adapter.
- [x] Extract thin grant/catalog/admin/demo mutation routes. Preserve publish-before-mark and idempotent worker behavior.
- [x] Run grant, ingestion, namespace, and full security tests.

## Task 4: Authorization, retrieval, and nonblocking persistence

**Files:** Create `app/db/rag.py`, `app/operations/{authorization,retrieval}.py`, `app/adapters/{async_persistence,connectors,providers}.py`, `backend/tests/test_authorization_operations.py`, and `backend/tests/test_async_persistence.py`; update backend dependency manifest/lock.

**Interfaces:** RagRepository supplies `authorization_snapshot(user_id: str, candidate: Candidate) -> AuthorizationSnapshot | None`, `candidate_identifiers(user_id: str, source_ids: tuple[str, ...], limit: int) -> list[Candidate]`, and `chunk_snapshots(candidate: Candidate) -> list[ChunkSnapshot]`. AsyncRagRepository provides matching awaitable methods. AuthorizationOperations provides `authorized(user_id: str, candidate: Candidate) -> bool` and `gate(user_id: str, evidence: list[Evidence]) -> None`. RetrievalOperations provides current `candidate_evidence` semantics. Pure `validate_answer(answer: Answer, evidence: list[Evidence]) -> None` preserves output constraints.

- [x] Add stub tests for complete local predicates, unknown/timeouts, and changes during the external check. Run and verify missing-operation failures.
- [x] Add controlled slow-repository test where an event-loop heartbeat progresses and no live ORM/session escapes; verify it detects blocking calls.
- [x] Implement snapshot repositories and Asyncer offloading of whole session-local calls; pin runtime dependency.
- [x] Extract shared local predicate, fresh external checks, ranking, and pure answer validation. Preserve limits and fail-closed connector handling.
- [x] Run authorization/nonblocking tests and all existing security/namespace tests.

## Task 5: Chat, history, disclosure, and atomic persistence

**Files:** Create `app/db/conversations.py`, `app/operations/{conversations,chat,disclosure}.py`, `app/routers/{conversations,citations}.py`, `backend/tests/test_chat_operations.py`, and `backend/tests/test_repository_transactions.py`; update tests to inject collaborators explicitly.

**Interfaces:** ConversationRepository supplies owner-scoped list/history/delete snapshots. ChatRepository provides `start_request(owner_id: str, conversation_id: str, body: ChatInput, body_hash: str) -> RequestSnapshot`, `claim_pending_request(request_id: str) -> RequestSnapshot | None`, `request_snapshot(request_id: str) -> RequestSnapshot | None`, `cancel_owned_request(owner_id: str, request_id: str) -> None`, `persist_answer_with_lineage(request_id: str, answer: Answer, evidence: list[Evidence]) -> bool`, and conditional safe failure. DisclosureRepository supplies owner-scoped answer/dependency snapshots and trusted citations.

- [x] Add operation tests for single claim/replay, pre-generation/pre-commit cancellation, invalid citations, and uncited-context revocation; run for expected failures.
- [x] Add real repository tests for halfway-lineage rollback, conversation deletion rollback, and cancelled completion writing no message/dependencies.
- [x] Implement owner/state-aware atomic repository capabilities and operations using async ports where required. Keep fresh pre-provider/pre-release gates.
- [x] Centralize history/citation/feedback/replay disclosure. Extract routers; replace old monkeypatch coupling with explicit injections while preserving observed guarantees.
- [x] Run chat, repository, and complete backend suites.

## Task 6: Native SSE, composition, lifespan, and workers

**Files:** Create `app/routers/chat.py`, `app/composition.py`, `backend/tests/test_sse.py`, and `backend/tests/test_composition.py`. Reduce `app/main.py`; adapt `app/jobs.py` and compatibility modules.

**Interfaces:** `create_container(settings: Settings, sessions=None) -> ApplicationContainer`; compatible `create_app(settings: Settings | None = None, sessions=None, container=None) -> FastAPI`. Event endpoint yields ServerSentEvent through EventSourceResponse. Preserve weaverag.sync/weaverag.dispatch task names and worker entrypoint.

- [x] Add real HTTP event tests for named started/stage/completed/cancelled/failed events, JSON, owner check before stream, revocation replay, and exactly-once generation; run for expected failures.
- [x] Implement native SSE with proxy buffering header and async polling; test comment/frame parsing with existing client.
- [x] Wire explicit dependencies/container, startup seed/recovery, and resource cleanup. Workers call shared ingestion/outbox operations through composition.
- [x] Remove duplicate legacy implementation, retain only necessary explicit exports, and verify all runtime SQL lives in db modules.
- [x] Run full tests and architecture checks; inspect deployment entrypoints.

## Task 7: Final compatibility and acceptance

**Files:** Update `docs/{openapi.json,implementation-status.md,verification.md}`, `docs/adr/012-backend-clean-architecture.md`, development runbook, README, and generated frontend API types as needed.

- [x] Run `make test` and `make types`. Compare paths, methods, statuses, schemas, operation IDs, and SSE media type with the pre-refactor schema; explain intentional documentation changes.
- [x] Run disposable SQLite Alembic upgrade and metadata drift check; exercise existing-schema startup through new imports.
- [x] Run four Playwright workflows against the refactored API/Vite proxy with disposable data. Record actual results and unavailable external-service checks.
- [x] Obtain a fresh whole-change review according to the execution skill and fix substantive findings, emphasizing the five Review Focus conditions.
- [x] Update architecture and verification docs; record development-only limits and the separate unavailable Codex Security scan.
- [x] Commit only requested changes if Git author identity is available; otherwise leave work reviewable and report that limitation.

## Self-review and execution status

All spec areas map to tasks: layers/contracts (1), identity/HTTP (2), grants/sync/outbox (3), authorization/retrieval/async (4), chat/disclosure/atomicity (5), SSE/composition/workers (6), and compatibility/migrations/browser/docs (7). The five Review Focus risks have explicit tests. Existing schema and entrypoints remain usable during migration. User approved the written plan and native execution. Implementation and acceptance completed on 2026-10-08; see docs/verification.md. Commits remain deferred because Git author identity is unset; no user identity was invented.

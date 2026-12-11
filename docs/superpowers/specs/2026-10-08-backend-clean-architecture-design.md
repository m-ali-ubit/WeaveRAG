# WeaveRAG backend architecture refactor

Date: 2026-10-08
Status: Approved, implemented, and verified locally on 2026-10-08

## Intent and scope

Refactor the complete existing backend using the project-local clean-architecture skill and the skill bundled with installed FastAPI 0.143.0. Make business rules testable without FastAPI or SQLAlchemy, separate HTTP concerns from persistence, and eliminate blocking database calls from async execution. The user approved the target architecture in chat by saying “do it”; this document makes that architecture reviewable before implementation.

The scope includes every backend application module, worker integration, Alembic metadata imports, backend tests, OpenAPI generation, and architecture/development documentation. The frontend participates through generated API types and browser verification. Existing runtime entrypoints remain app.main:app and app.jobs.celery. This refactor retains the development-only serving boundary and the current synthetic connectors and extractive provider.

## Current problems

- app/main.py is 627 lines of application setup, middleware, HTTP endpoints, SQL, identity/session logic, resource ownership, history assembly, and job orchestration.
- app/services.py combines local authorization, external permission checks, candidate discovery, ranking, generation, request state changes, answer validation, lineage persistence, and disclosure.
- Business logic imports SQLAlchemy and concrete ORM models. Authentication imports FastAPI and accesses the session factory through request.app.state.
- Async routes, RAG methods, and the synthetic async connector perform synchronous SQL directly on the event loop.
- SSE frames are hand-formatted despite installed FastAPI's native SSE implementation.
- Sync enqueue reuses a pending job from an older grant generation after reconnect; the worker then cancels that job. This sequence was reproduced with a disposable SQLite database.

## Chosen approach and alternatives

Use explicit architectural layers, grouped by capability within each layer. Compared with only extracting routers, this also removes framework and persistence coupling from the operations. Compared with introducing an entirely new async database stack, it keeps tested SQLAlchemy transactions and migrations while moving synchronous persistence behind an async adapter where needed. Avoid a generic CRUD abstraction for authorization and multi-row workflows: capability-specific Protocols expose the actual transactional operations required by the application.

Retain SQLAlchemy rather than migrating to SQLModel during this refactor. Both skills' simplicity and compatibility principles favor reusing the current mapped schema; changing ORM technology provides no necessary benefit for the approved architecture.

## Target modules

```
backend/app/
  main.py
  composition.py
  config.py
  routers/
    dependencies.py
    errors.py
    middleware.py
    health.py
    sessions.py
    catalog.py
    grants.py
    conversations.py
    chat.py
    citations.py
    demo.py
    admin.py
  operations/
    sessions.py
    grants.py
    conversations.py
    chat.py
    authorization.py
    retrieval.py
    disclosure.py
    ingestion.py
    outbox.py
    catalog.py
  ports/
    identity.py
    conversations.py
    grants.py
    rag.py
    ingestion.py
    providers.py
  db/
    database.py
    models.py
    identity.py
    conversations.py
    grants.py
    rag.py
    ingestion.py
    outbox.py
  models/
    api.py
    identity.py
    rag.py
    jobs.py
    errors.py
  adapters/
    connectors.py
    providers.py
    secrets.py
    async_persistence.py
  jobs.py
```

Each module has a focused responsibility. Related small modules may be combined if implementation shows they share one responsibility; the layer boundaries and capability ownership are mandatory. main.py creates the application, registers middleware/errors and routers, and manages lifespan. composition.py wires concrete repositories, adapters, and operations. Routers receive operations through typed dependencies and never execute SQL. Operations import ports and shared models, never FastAPI, SQLAlchemy, Celery, or db modules. Database modules own queries, ORM objects, and transaction/session lifetimes. Adapters implement external-service and execution interfaces. Shared records never expose ORM instances or live sessions.

## Data and dependency contracts

Use Protocols owned by consuming operations. Use immutable dataclasses for internal snapshots and Pydantic models for public HTTP inputs and outputs and validated provider messages. Avoid passing untyped dictionaries between layers, except explicitly validated JSON persisted answer bodies.

Repository methods correspond to capabilities rather than arbitrary table CRUD. Examples include load_session_identity, list_owned_conversations, claim_pending_request, load_authorization_snapshot, select_candidate_identifiers, load_authorized_chunks, persist_answer_with_lineage, enqueue_sync_with_outbox, reconcile_fixture_revision, and mark_dispatched. Repository contracts distinguish absent resources, conflicts, and unavailable persistence with typed application errors.

Identity operations return a principal snapshot with user ID, subject, display name, role, and active status; no ORM User crosses the persistence boundary. HTTP adapters read cookies, headers, and request methods, then pass primitive inputs to session operations. Authentication, CSRF comparisons, expiry, and administrator policy stay separately testable.

Use Annotated dependency aliases for principals and operation objects. Function dependencies obtain the explicitly constructed application container; endpoints do not navigate arbitrary app.state collaborators. Constructors accept the exact ports they consume. The Celery entrypoint obtains the same operation wiring through composition, not HTTP dependencies.

## Transactions and async execution

Keep SQLAlchemy synchronous persistence. Synchronous API operations execute as regular def endpoints through FastAPI's threadpool. Async operations call an explicit asynchronous repository adapter that runs each complete synchronous repository call in a worker thread. Prefer Asyncer as the installed FastAPI skill recommends; pin any introduced runtime dependency and update the backend lockfile.

Every worker-thread repository call creates, uses, and closes its own SQLAlchemy session on that thread. No ORM object, session, or transaction is shared across await points or threads. Return detached typed snapshots. Repository calls own complete transactions and rollback on failure. The composition root owns the engine and closes it during lifespan shutdown; worker entrypoints close their own resources through context managers.

Atomic persistence capabilities include:

- Creating a session with its login audit event.
- Grant mutations with audit events.
- Enqueuing a generation-bound sync job and its unique outbox row.
- Conditional pending-to-running request claim.
- Conditional running-to-completed transition with message and every evidence dependency.
- Conversation deletion with messages, dependencies, and requests.
- Fixture revision activation and sync completion.

Authorization decisions and workflow rules belong to operations. Repositories additionally enforce transactional ownership and state preconditions when concurrent writes could invalidate an earlier snapshot. Keep conditional request completion atomic against cancellation. Do not hold a database transaction open during source permission checks or provider generation.

## Authorization and RAG responsibilities

Authorization operations validate principal activity, grant ownership, generation, active/selected state, connection/document egress, namespace/source identity, tombstone state, scope generation, and active revision identity/state. Obtain a fresh external source verdict, then re-read local authorization state. Apply the same local predicate before and after the external check so checks do not drift.

Retrieval selects identifiers before private content, invokes authorization, obtains permitted chunk snapshots, ranks deterministically, and assembles evidence. Preserve existing candidate/evidence bounds, lexical search semantics, and stable evidence identifiers.

Chat operations claim requests, retrieve evidence, perform fresh pre-provider gates, check cancellation, invoke the provider, validate its answer, perform fresh pre-release gates, and atomically persist the answer plus all supplied evidence dependencies. Answer validation remains a pure function. Provider output cannot grant access or supply trusted citation metadata.

Disclosure operations verify message ownership, reauthorize all evidence dependencies including uncited context, and assemble trusted citation metadata. History, citation lookup, feedback, and completed SSE replay use this same operation. Denied or unknown permissions fail closed and never reveal private titles or excerpts.

Broad exception handling is retained only at explicit trust boundaries that require fail-closed behavior: source adapters, generation/request supervision, and the final HTTP exception handler. Expected application errors use typed exceptions. Cancellation propagates rather than being mislabeled as a provider failure. Safe public error codes remain compatible; internal errors do not disclose rejected input or credentials.

## HTTP and SSE compatibility

Keep existing paths, verbs, successful status codes, cookie attributes, CSRF/origin rules, resource-unavailable behavior, and request/response schemas. Router-level prefixes and tags organize routes. Explicit return types and existing response models validate/filter public responses. Preserve operation IDs where practical; compare generated schemas for consumer-visible differences.

Replace manual SSE formatting with fastapi.sse.EventSourceResponse and ServerSentEvent. Retain named started, stage, completed, cancelled, and failed events with existing JSON payloads. Preserve buffering and reauthorization before completed emission and the proxy buffering header. Heartbeat comments, if emitted by the native implementation, carry no application data and must be ignored by the client. Verify actual wire events and replay behavior, not only generator return values. Check ownership before beginning a stream; monitor disconnect while waiting. Database polling uses the async persistence port.

## Ingestion, workers, and the reconnect correction

Move deterministic chunking and revision orchestration into ingestion operations; fixture definitions belong to the synthetic adapter. Persistence owns revision/chunk writes and transaction boundaries. Preserve namespace isolation and the independent synthetic permission authority.

Deduplicate pending sync requests only within the current grant generation. Older pending jobs retain their recorded generation and are cancelled by the worker's existing validity checks; they cannot absorb a new-generation enqueue. Repeated enqueue in the same generation returns the same job and outbox row. Keep publish-before-mark outbox behavior and handler idempotency. This refactor does not claim distributed leases or PostgreSQL/Redis integration acceptance from SQLite tests.

## Migration and compatibility strategy

Preserve table names, columns, constraints, revision IDs, and seeded data identities. Move ORM definitions without creating replacement metadata or a new Base. Update Alembic imports to canonical db modules. Existing development databases must remain usable without a schema migration unless a concrete requirement discovered during implementation is separately reviewed.

Keep small explicit compatibility exports for existing app.persistence, app.domain, app.ingestion, app.security, and app.services imports only where existing test/tool entrypoints require them. These modules contain no duplicate implementation. Update internal imports to canonical modules; operations and routers cannot use compatibility exports to bypass layer boundaries. Replace implementation monkeypatches in tests with explicit operation/provider/connector injection while retaining the same observed guarantees.

## Acceptance and validation

1. Run the existing backend suite and retain every ownership, revocation, scope, generation, namespace, cancellation, lineage, idempotency, production-gating, encryption, and safe-error guarantee.
2. Add database-free operation tests using focused repository stubs and deterministic clocks/token sources where applicable.
3. Add import-boundary checks: operations/models/ports cannot import FastAPI, SQLAlchemy, Celery, db, or composition; routers cannot import ORM models or execute persistence directly.
4. Add reconnect/enqueue regression coverage and same-generation deduplication coverage; prove old jobs cancel while current jobs complete.
5. Verify atomic answer/lineage persistence, rollback, ownership preconditions, and cancellation with real repository tests.
6. Verify async persistence calls do not block the event loop and session lifetimes stay within individual worker calls.
7. Exercise native SSE named events, JSON payloads, replay without duplicate generation, revocation on replay, cancellation, and owner checks.
8. Run Ruff and frontend TypeScript/production build. Regenerate OpenAPI/types and examine compatibility changes.
9. Apply Alembic to a disposable SQLite database and run metadata drift checks. Exercise an existing-schema database through the new module imports.
10. Run the four existing browser workflows against the refactored API with disposable demo data. Record actual results and explicitly identify any unavailable environment-dependent checks.

Architecture success means operations can be tested without a database or web server, every runtime SQL query is confined to persistence, entrypoints share explicit composition, and RAG still enforces fresh authorization at each existing disclosure boundary.

## Risks and limits

The highest risks are weakening authorization while splitting orchestration, losing atomic multi-row updates, changing SSE payloads, leaking ORM state across threads, and masking request cancellation. The acceptance checks target these directly. Work incrementally with a passing suite after each migrated capability. Preserve deployment and worker entrypoints throughout the transition.

Production identity, vendor connectors, real generation, embeddings, distributed request execution, retention, budgets, and external acceptance remain separate milestones. The previously requested Codex Security scan remains unavailable until its required scan tools are exposed; local verification must not be attributed to that plugin.

## Review record

Self-review: the specification has concrete layer rules, capability ownership, transaction and async policies, compatibility criteria, a reproduced bug correction, and measurable acceptance checks. No unresolved placeholders are used. The user approved this specification and the subsequent implementation plan. Native execution completed; measured results are recorded in docs/verification.md.

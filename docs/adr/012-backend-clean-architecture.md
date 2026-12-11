# ADR-012: Separate backend operations from HTTP and persistence

Date: 2026-10-08
Status: Implemented; development acceptance verified locally

## Decision

Apply the project-local clean-architecture skill and FastAPI 0.143.0's bundled skill to the whole current backend. `app/main.py` owns lifecycle and router registration; `app/composition.py` chooses and wires collaborators. `routers/` contains the HTTP adapters, `operations/` owns workflows, `ports/` defines structural repository contracts, `models/` contains validated schemas and detached snapshots, `db/` owns SQLAlchemy models/queries/transactions, and `adapters/` contains external-service and execution implementations.

Operations and shared models do not import FastAPI, SQLAlchemy, Celery, database implementations, or composition. HTTP routers receive an operation-only container through typed `Annotated` dependencies; they never execute SQL or call repositories. Compatibility imports in the former flat modules keep existing scripts/tests usable without duplicating the implementation.

Keep the existing SQLAlchemy schema and one canonical Base. Moving ORM definitions does not require a schema migration. Keep `app.main:app` and `app.jobs.celery` runtime entrypoints and registered task names. Retain SQLite development and the unverified PostgreSQL/Redis Compose target.

## Async and transaction policy

Synchronous endpoints use FastAPI's threadpool. Async operations use explicit Asyncer adapters; each complete blocking repository call creates/uses/closes its session inside the same worker thread. No ORM instance or live session crosses an await or thread boundary. The synthetic source connector also offloads its permission query. HTTP identity dependencies are ordinary synchronous functions.

Repositories own atomic multi-row capabilities: sessions/audits, grant mutations/audits, sync enqueue/outbox/audit, revision activation, conversation graph deletion, and answer/all-lineage persistence. Completion conditionally updates only a running request before inserting a message and dependencies, protecting the cancellation race. Failure rolls back the entire transaction.

Local source eligibility is a capability backed by one complete relational SQL predicate, used both before and after the external verdict. Operations require a fresh source ALLOW and fresh local state, including unchanged source reference. This retains coherent relational reads without exposing ORM objects to business logic. Alternate repository implementations must satisfy that contract. Tests mutate every applicable predicate group during the external check.

## FastAPI integration

Use capability routers with prefixes/tags, typed principal and operation dependencies, validated return types, and native `EventSourceResponse`/`ServerSentEvent`. SSE request ownership is a dependency because generator-body exceptions occur after headers begin; ownership failures remain HTTP 404. Retain generic progress, buffered validated answers, replay reauthorization, named JSON payloads, and disabled proxy buffering. Browser EventSource handles heartbeat comments.

All existing 26 paths, HTTP verbs, operation IDs, input/output JSON schemas, and non-SSE responses match the saved original schema. OpenAPI now describes native SSE events rather than carrying an extra undocumented JSON response. No frontend behavior change was needed.

## Intentional correction

Pending sync requests are deduplicated by grant and current grant generation. A job queued before disconnect/reconnect can no longer absorb the fresh enqueue. Old jobs cancel against the original generation; new jobs complete; same-generation repeated enqueue reuses one job/outbox.

## Consequences and remaining limits

Business operations have database-free tests; real repository tests verify transaction failure and authorization races. One aggregate async RAG Protocol remains shared by several consumers; splitting it into narrower per-consumer Protocols is nonblocking follow-up identified by the fresh reviewer. Internal snapshots are grouped in `models/records.py` rather than speculative per-type modules.

The refactor keeps the development-only boundary described by ADR-011. Real identity/connectors/providers, distributed request execution, recovery/leases, budgets/retention, and service integration acceptance remain separate milestones. A completed Codex Security plugin scan is not claimed: its required scan tools were unavailable in this session.

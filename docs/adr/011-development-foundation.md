# ADR-011: A development-only permission slice before real source onboarding

Date: 2026-10-08
Status: Accepted implementation boundary; production acceptance outstanding

The design requires staged delivery and source-verifiable access. The repository initially contained only the design and license. No client IdP, OAuth registrations, allowed source organizations, processor approvals, or test accounts have been configured.

Implement a locally runnable foundation using explicit synthetic personas, a separate mock source-authority table, SQLAlchemy persistence, Alembic, typed HTTP schemas, React, and worker/outbox code. Keep production startup blocked. Google Drive and SharePoint are unimplemented; Notion is authorization-gated. Generation is local sentence extraction and search is bounded local lexical matching over already-authorized chunks. Never present these as live integrations, embeddings, AI inference, or production permission proof.

Local development uses SQLite for reproducibility on machines without Docker. The Compose development target uses PostgreSQL/pgvector and Redis. SQLite does not validate production SQL, vector recall, or queue semantics. There is no vector index/profile yet. The demo chunker uses 120 words/20 words of overlap; this is a development fixture pipeline, not the proposed production tokenizer policy. No files are uploaded or parsed, so no unsupported parser is represented as sandboxed.

The web client is generated against the actual OpenAPI response/request schemas. Answers are plain text paragraphs: HTML and arbitrary provider URLs are rejected; citation metadata is assembled by the backend. SSE emits generic progress plus one validated completed payload, minimizing intermediate disclosure; granular validated answer_delta/citations events remain pending.

Opaque random tokens are hashed in the session database. Cookies are HttpOnly and SameSite Strict; a per-session CSRF token protects mutations. Login is deliberately synthetic and unsuitable for shared hosting. Source disconnect increments generation; old history stays unavailable after reconnect. No source-derived history is sent back to generation in this slice. Conversation titles remain neutral/user-authored.

Pinned package manifests and lockfiles record tested runtime dependencies. Node 22.16.0 and Python 3.13 were used locally. Docker base tags are explicit, but image digests, a current image security review, real PostgreSQL/Redis testing, infrastructure secrets, OIDC, and deployment hardening are production prerequisites.

Consequences: an executable place to develop and test permission invariants; no implied completion of M0 source feasibility or M1 real login; no external credentials accepted; no relaxation of PR-07. External milestone acceptance remains explicitly unverified.

References used for implementation: [FastAPI security](https://fastapi.tiangolo.com/tutorial/security/), [SQLAlchemy session transactions](https://docs.sqlalchemy.org/en/20/orm/session_basics.html), [Celery idempotent task guidance](https://docs.celeryq.dev/en/stable/userguide/tasks.html), [Vite runtime requirements](https://vite.dev/guide/).

# Implementation and acceptance tracking

Date: 2026-10-09
Release: client-workspace development slice; production acceptance pending

The canonical requirements are in [WeaveRAG_Design.md](../WeaveRAG_Design.md), version 1.1. Each client workspace has an initial administrator, invited members, one Google Drive or SharePoint connection, and at most one active AI configuration. Notion is deferred. Code and fixture verification are recorded separately from live vendor acceptance.

| Area | Implemented | Remaining acceptance / work |
|---|---|---|
| Workspace foundation | Workspace-local memberships, organization/source generation, scoped sessions, migration preserving demo records, operator provisioning CLI | Production identity/operations acceptance |
| Administration | Hashed seven-day one-time invitations, revocation, member removal, last-admin protection, locked mutation actor rechecks | Production invitation delivery policy; no email service is implemented |
| Source identity | Google/Microsoft PKCE, state/nonce, signed ID tokens, browser-bound callbacks, Google verified organization/email and Microsoft immutable directory ID binding | Real app registrations, consent, restricted/guest/account cases |
| Credentials | Purpose-bound encrypted persistence, token refresh with optimistic versions, provider key rotation/deletion, safe errors and access-log redaction | Root-key rotation tooling, cross-process vendor refresh-token acceptance |
| Google Drive | Folder validation, bounded traversal, text/Docs/PDF/DOCX reads, admin ingestion, member delegated content proofs | Real shared-drive/group/restriction/resource-key/revocation coverage, incremental change feeds |
| SharePoint | Folder validation, drive/item traversal, supported content reads, delegated tenant/member checks | Real inheritance/guest/conditional-access/protection/revocation coverage, delta feeds |
| Source lifecycle | One active connection, root generations, disconnect, atomic source switch plus recovery invitation, old identity/session/grant/job/request invalidation | Scheduled live-source worker sync; current live sync is manual full reconciliation |
| AI providers | Multiple write-only OpenAI/Anthropic configurations, one atomic active pointer, approved models, request ID/version snapshots, structured Responses/Messages generation | Real account/model readiness checks, usage budgets, live generation acceptance |
| Retrieval and disclosure | Identifier-first candidates, fresh access before generation/release, complete lineage, history/citation/feedback/SSE replay rechecks | Production hybrid FTS/vector retrieval, embeddings, evaluation and load coverage |
| Parsing | Bounded UTF-8 text/Markdown, Google Docs export, PDF/DOCX parsing in a credential-free resource-limited subprocess | Full hostile-parser sandbox, OCR/advanced formats/dedicated HTML normalization |
| UI | Source-specific login, invitation acceptance, admin members/source/provider controls, private chat/history, active model display, session cleanup | Live tenant workflows and client acceptance |
| Operations | Existing demo Celery/outbox/Compose, typed OpenAPI/client schemas, development production gate | Live-source background sync, distributed request leases, retention/restore/rate limits/production deployment |

## Confirmed requirement mapping

| Requirement | Evidence |
|---|---|
| PR-01 connector architecture | Source/provider ports and isolated vendor adapters |
| PR-02 client boundary | Workspace-local users, source ownership predicates, scoped admin metadata; dedicated deployment remains the operating model |
| PR-03 one Drive/SharePoint source, no Notion | Active workspace connection pointer, source-switch invalidation, catalog/UI scope |
| PR-04 OpenAI/Claude | Structured generation adapters and fixed-endpoint fixture contract tests |
| PR-05 multiple configurations, one active | Encrypted provider CRUD/rotation, locked activation, request configuration snapshots |
| PR-06 approved stack | FastAPI/React/SQLAlchemy/Alembic; existing PostgreSQL/Redis/Celery/Compose foundation |
| PR-07 individual source permissions | Delegated member reads without admin credential fallback; real-account acceptance still required |
| PR-08 design first | Workspace spec and reviewed implementation plan |
| PR-09 workspace and initial admin | Operator-only CLI and initial admin invitation |
| PR-10 admin-managed members | Invitation/member routes, transaction-level actor validation, last-admin guard |
| PR-11 source-associated sign-in | Workspace-specific Google/Microsoft OAuth and immutable membership binding |
| PR-12 safe source switching | Atomic switch/recovery invitation and generation-based invalidation |

## Verified evidence

- Backend: 94 tests passed; Ruff passed; TypeScript/Vite production build and generated API schemas passed.
- Browser: 34 tests passed against an isolated migrated API and intercepted vendor boundaries, including original permission/lifecycle/mobile workflows and new source-specific login/admin flows.
- PostgreSQL: populated foundation-to-workspace migration, concurrent single-provider activation, atomic source-switch rollback, and stale-admin mutation rejection passed in a temporary local PostgreSQL 17 container.
- Independent read-only review found stale-admin write authorization and non-atomic source-switch recovery. Both were reproduced by failing tests and fixed; the final suites passed.

Detailed evidence is in [verification](verification.md). These results do not certify live Google/Microsoft permissions, real generation accounts, production deployment, or a formal Codex Security scan.

## External inputs still needed

Client-owned Google/Microsoft OAuth registrations and consent; allowed organization/roots; test users with distinct rights and revocation authority; approved OpenAI/Anthropic accounts/models; hosting, processor, retention, and recovery policies. Supply secrets through server configuration or a secret manager, not repository files or chat.

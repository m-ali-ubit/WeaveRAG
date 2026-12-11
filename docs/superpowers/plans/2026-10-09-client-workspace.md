# Client Workspace Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:executing-plans for native execution, or superpowers:subagent-driven-development if the user selects delegation. Track the steps below with checkboxes.

**Goal:** Deliver admin-managed client workspaces with invitations, one Google Drive or SharePoint connection, delegated member permissions, and one active AI provider.

**Architecture:** Extend the existing Clean Architecture boundaries with workspace-scoped identity, connection, and provider services. Separate admin ingestion credentials from delegated member access credentials. Preserve identifier-first retrieval and fresh disclosure authorization.

**Tech Stack:** Python 3.12+, FastAPI, SQLAlchemy/Alembic, PostgreSQL/SQLite, HTTPX, React/TypeScript, pytest, Playwright. Select and pin a maintained OAuth/OIDC validation library using current official documentation before implementing OAuth; do not write JWT signature validation manually.

**Spec:** `docs/superpowers/specs/2026-10-09-client-workspace-design.md`

## Execution record

Native execution was approved by the owner. The client-workspace feature slice is implemented and verified by 94 backend tests, 34 browser tests, and PostgreSQL migration/concurrency checks. See `docs/adr/014-client-workspaces.md`, `docs/implementation-status.md`, and `docs/verification.md` for review decisions and exact delivery boundaries. The original broader plan is retained below; scheduled live-source worker feeds, vendor readiness checks, live-account acceptance, and production hardening are still pending rather than marked complete.

## Global Constraints

- A workspace has at most one active document connection, of type Google Drive or SharePoint.
- Multiple AI provider configurations are allowed, with at most one active generation configuration.
- Notion is excluded from this implementation and from the user-facing catalog.
- Administrators do not receive an automatic document-read bypass.
- Never return tokens in API views or logs.
- Deny and unknown both exclude document content.
- Preserve these guarantees: fresh checks before generation, release, history, citations, and replay, with full evidence lineage.
- Retain the production gate until real-account acceptance passes.
- Preserve existing changed/untracked files. Do not include unrelated staged changes in commits. Commits require an already configured Git author; do not invent one.

## Review Focus

- An invitation opened in the wrong signed-in account must not join or silently merge accounts; Task 2 tests this.
- Overlapping OAuth refreshes must not overwrite newer refresh credentials or reuse a consumed callback; Task 3 tests this.
- Source switching during a running request or worker sync must prevent old-source content release; Task 4 tests this.
- Concurrent activation and deletion must leave one valid provider selection or none; Task 5 tests this.
- A revoked source session while viewing old history must remove disclosure without revealing restricted titles; Tasks 4 and 6 test this.

## Task 1: Workspace ownership and migration

**Files:** Modify `backend/app/db/models.py`, `backend/app/models/identity.py`, `backend/app/db/identity.py`, `backend/app/operations/sessions.py`, `backend/app/db/grants.py`, `backend/app/db/rag.py`, `backend/app/db/conversations.py`, `backend/app/db/ingestion.py`, `backend/app/db/outbox.py`, `backend/app/composition.py`, and associated ports/records. Create `backend/migrations/versions/c9a6d13f0b21_client_workspaces.py` and `backend/tests/test_workspaces.py`.

**Interfaces:** Add `workspace_id: str` and `membership_id: str` to `Principal`, deriving role/active state from membership. Add workspace-scoped lookup arguments to repositories; ownership APIs consume the authenticated membership rather than globally scoped user role. Workspace holds nullable `active_connection_id`, `active_provider_id`, and integer `generation`; memberships carry role/state.

- [ ] Write failing tests `test_cross_workspace_conversation_denied`, `test_cross_workspace_grant_denied`, `test_workspace_admin_cannot_read_other_workspace_audit`, and `test_demo_migration_preserves_history`; assert no cross-workspace rows/content return and existing demo lineage survives migration.
- [ ] Run `.venv/bin/pytest backend/tests/test_workspaces.py -q`; confirm failures exercise missing workspace behavior.
- [ ] Implement schema, foreign-key ownership constraints, workspace-scoped principals/repositories, and migration from existing demo records into a development workspace. Preserve public demo behavior where possible, updating schemas explicitly when needed.
- [ ] Run `.venv/bin/pytest backend/tests/test_workspaces.py backend/tests/test_security.py backend/tests/test_ingestion.py backend/tests/test_architecture.py -q`; require all pass. Repeat migration/constraint coverage against PostgreSQL.
- [ ] Review the diff; commit only this task's files if author identity is configured.

## Task 2: Provisioning and invitation lifecycle

**Files:** Create `backend/app/models/workspaces.py`, `backend/app/ports/workspaces.py`, `backend/app/db/workspaces.py`, `backend/app/operations/workspaces.py`, `backend/app/routers/workspaces.py`, `backend/app/cli.py`, and `backend/tests/test_invitations.py`. Modify container contracts/composition and router registration.

**Interfaces:** `WorkspaceOperations.provision(name: str, source: str, organization: str, admin_email: str) -> ProvisionedWorkspace`; `invite(principal: Principal, email: str, role: str) -> InvitationLink`; `accept(token: str, identity: VerifiedIdentity) -> Principal`; `remove(principal: Principal, membership_id: str) -> None`. `VerifiedIdentity` contains validated issuer/subject/organization and provider-established invitation match attributes.

- [ ] Write failing tests `test_admin_provision_requires_operator_path`, `test_invite_requires_admin`, `test_invite_wrong_account_denied`, `test_invitation_expiry_replay_and_revocation`, `test_removed_member_session_denied`, and `test_last_admin_cannot_be_removed`.
- [ ] Run `.venv/bin/pytest backend/tests/test_invitations.py -q`; confirm expected failures.
- [ ] Implement operator CLI provisioning, random hashed one-time invitations, atomic acceptance, organization/source-generation binding, admin guards, membership removal, and session/grant invalidation. Return copyable invitation links; send no email.
- [ ] Run invitation and workspace tests; require all pass, including concurrent acceptance on PostgreSQL.
- [ ] Review the diff and make a task-only commit when possible.

## Task 3: Google/Microsoft OAuth and encrypted credentials

**Files:** Create `backend/app/models/oauth.py`, `backend/app/ports/oauth.py`, `backend/app/db/oauth.py`, `backend/app/operations/oauth.py`, `backend/app/adapters/oauth.py`, `backend/app/routers/oauth.py`, and `backend/tests/test_oauth.py`. Modify `backend/app/config.py`, `backend/app/adapters/secrets.py`, sessions/composition, migration models, dependency declarations and lockfile.

**Interfaces:** `OAuthOperations.start(workspace_id: str, intent: str, invitation_token: str | None) -> OAuthStart`; `callback(state: str, code: str, browser_binding: str) -> LoginResult`. `CredentialStore.load(credential_id: str, purpose: str) -> CredentialSnapshot` and `replace(credential_id: str, expected_version: int, value: CredentialValue) -> CredentialSnapshot` enforce optimistic refresh versions and purpose binding.

- [ ] Read current Google/Microsoft official OAuth/OIDC documentation and selected library documentation; pin the library and document required registrations, scopes, and exact callback URLs.
- [ ] Write failing tests for wrong issuer/tenant/provider/account, invalid signature/audience/nonce/state, callback replay, expired transactions, source-generation changes, token leakage, and overlapping refresh preserving the newest credential.
- [ ] Run `.venv/bin/pytest backend/tests/test_oauth.py -q`; confirm expected failures.
- [ ] Implement PKCE/state/nonce, browser-bound single-use transactions, vetted token validation, separate admin/member intents, delegated document scopes, encrypted token persistence/refresh/reconnect, and source-associated cookie sessions. Validate Microsoft account invitation matching through supported provider-established identity; do not trust arbitrary email-like claims.
- [ ] Run OAuth, invitations, workspace, and existing session/security tests; require all pass.
- [ ] Review the diff and make a task-only commit when possible.

## Task 4: One-source management, ingestion, and delegated read proofs

**Files:** Create `backend/app/models/connections.py`, `backend/app/operations/connections.py`, `backend/app/db/connections.py`, `backend/app/routers/connections.py`, `backend/app/adapters/google_drive.py`, `backend/app/adapters/sharepoint.py`, `backend/app/adapters/parsing.py`, and `backend/tests/test_live_source_contracts.py`. Modify ingestion ports/workflows/jobs, authorization/disclosure, catalog, grants, and workspace persistence.

**Interfaces:** `ConnectionOperations.configure(principal: Principal, input: ConnectionInput) -> ConnectionView`; `disconnect(principal: Principal) -> None`; `start_switch(principal: Principal, source: str) -> OAuthStart`. Source adapters implement existing `check_read_access(user_id: str, ref: SourceRef) -> AccessVerdict`, resolving the current workspace membership's delegated credential. Extend ingestion with `SourceIngestion.discover(context: SyncContext) -> tuple[PreparedDocument, ...]` plus revision/tombstone reconciliation.

- [ ] Write failing tests for multiple active sources, cross-workspace source IDs, admin-only visibility denied to a member, scope escape, inherited/group access under delegated authority, vendor denial/outage/throttling, pagination/deletion, unsupported formats, and generation races during switch/reconnect.
- [ ] Run `.venv/bin/pytest backend/tests/test_live_source_contracts.py -q`; confirm expected failures.
- [ ] Implement approved-root management, source states and transactional switching. Invalidate old sessions/grants/callbacks/invitations/jobs and prevent old-source disclosure; preserve single-use admin switch completion and operator recovery.
- [ ] Implement vendor ingestion and delegated content-read/export proofs with bounded HTTP retries, pagination, refresh, and safe error mapping. Begin with plain text and Google Docs exports; add PDF/DOCX only with bounded isolated parsing and corresponding malformed-input tests. Unsupported formats must report explicitly.
- [ ] Run source contract, ingestion, security, workspace, and OAuth tests, including revocation before generation/release and history/citation/replay access. Verify PostgreSQL concurrent source activation and stale worker completion.
- [ ] Review the diff and make a task-only commit when possible.

## Task 5: Provider credentials, activation, and real generation

**Files:** Create `backend/app/models/provider_settings.py`, `backend/app/ports/provider_settings.py`, `backend/app/db/provider_settings.py`, `backend/app/operations/provider_settings.py`, `backend/app/routers/providers.py`, `backend/app/adapters/openai.py`, `backend/app/adapters/anthropic.py`, and `backend/tests/test_provider_settings.py`. Modify chat/request snapshots, provider ports/composition, catalog/model profiles, and migrations.

**Interfaces:** `ProviderSettingsOperations.create(principal: Principal, input: ProviderInput) -> ProviderView`; `activate(principal: Principal, configuration_id: str) -> ProviderView`; `delete(principal: Principal, configuration_id: str) -> None`; `resolve(principal: Principal) -> ProviderSnapshot`. Vendor adapters implement `generate(question: str, evidence: list[Evidence]) -> Answer`; request snapshots record configuration ID/version and approved model.

- [ ] Read current official OpenAI/Anthropic generation and structured-output contracts. Write failing tests for admin-only writes, write-only keys, missing encryption key, foreign/inactive provider selection, concurrent activation/deletion, revoked in-flight config, invalid citations, and absence of automatic fallback.
- [ ] Run `.venv/bin/pytest backend/tests/test_provider_settings.py -q`; confirm expected failures.
- [ ] Implement encrypted CRUD/rotation, safe readiness checks, atomic activation, fixed endpoints/approved model profiles, server-side active selection, request configuration snapshots, bounded generation, and answer validation. Preserve independent embedding configuration and clearly identify existing local retrieval.
- [ ] Run provider, chat/security, and workspace tests; verify activation/deletion races on PostgreSQL and no credential values in responses/audits/errors.
- [ ] Review the diff and make a task-only commit when possible.

## Task 6: Integrated client and administration UI

**Files:** Modify `frontend/src/components/LoginPage.tsx`, `frontend/src/components/Sidebar.tsx`, `frontend/src/components/WorkspaceShell.tsx`, `frontend/src/pages/SourcesPage.tsx`, `frontend/src/pages/ProvidersPage.tsx`, `frontend/src/hooks/useSession.ts`, `frontend/src/hooks/useWorkspace.ts`, `frontend/src/App.tsx`, API client/types, and generated schema. Create `frontend/src/pages/MembersPage.tsx`, `frontend/src/pages/InvitationPage.tsx`, and `frontend/tests/client-workspace.spec.ts`.

**Interfaces:** Consume workspace/session, invitation, OAuth, connection, and provider routes from Tasks 1–5 using generated OpenAPI types. Server resolves source/provider; client carries neither secret credentials after submission nor an arbitrary user identity for authorization.

- [ ] Write failing browser flows covering Google/Microsoft workspace sign-in, wrong invitation account, admin invitation links, source setup/reconnect/switch, provider CRUD/activation, member read restrictions, session reset, and revoked history without restricted title leakage.
- [ ] Run the targeted Playwright file; confirm failures exercise missing UI.
- [ ] Implement source-specific client login, invitation acceptance, member management, admin-only source/provider controls, one-source chat, and meaningful disconnected/reconnect/provider errors. Remove Notion and multi-source selection. Preserve accessibility, mobile navigation, request cancellation, and session-bound private state.
- [ ] Run `make types`, `make test`, and browser tests with the repository-local Node/browser runtimes. Require passing type/build checks and existing demo/browser regressions as well as the new flows.
- [ ] Review the diff and make a task-only commit when possible.

## Task 7: Operational documentation and final acceptance

**Files:** Update `README.md`, `docs/implementation-status.md`, `docs/verification.md`, deployment environment examples, and `docs/runbooks/client-workspaces.md` (create).

**Interfaces:** Operator CLI and configuration documented in Tasks 2–5. Live acceptance consumes configured credentials and real A/B test accounts; automated fixtures cannot replace it.

- [ ] Document provisioning, Google/Microsoft registrations/scopes, invitation distribution, key persistence/rotation, supported formats, reconnect/source-switch recovery, provider setup, and missing-configuration behavior.
- [ ] Run `make test`, `make types`, client browser tests, PostgreSQL migrations/concurrency tests, and Docker smoke where the environment supports them. Record exact command results and unresolved failures.
- [ ] With operator-supplied accounts, exercise direct/inherited/group access, restricted user denial, consent expiry, mid-request revocation, source switching, and supported formats separately for Google Drive/SharePoint; exercise both real generation providers. Keep live acceptance explicitly pending when credentials are absent.
- [ ] Review the entire change against the spec; fix findings and rerun affected checks. Preserve production gating until live identity/source/provider acceptance passes.
- [ ] Report delivered behavior, verification evidence, and any external configuration or acceptance remaining. Do not describe planning or mocked integrations as completed live functionality.

## Plan self-review and execution handoff

Each design area maps to Tasks 1–7; ownership precedes external access, source authorization precedes real generation, and UI consumes generated contracts. All five Review Focus conditions have tests assigned above. Existing dirty/untracked files and missing Git author identity remain environmental constraints.

Recommended execution: native, in this session, because tasks depend closely on the existing identity and RAG interfaces. User review of this plan and execution choice is required by the planning workflow before implementation. A worktree would contain only the initial commit because most application files are untracked; preserve the current application and discuss isolation only if needed rather than silently implementing against an incomplete checkout.

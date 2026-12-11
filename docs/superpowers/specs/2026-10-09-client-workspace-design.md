# Client workspace, source identity, and provider configuration

Date: 2026-10-09
Status: Approved by the owner; client-workspace slice implemented and fixture-verified. See ADR-014 for explicit delivery limits.

## Agreed outcome

Provision a workspace for each client with an initial administrator. Administrators configure its document connection, invite members, and configure AI providers. Members sign in with the identity provider associated with the document source and query only documents they can currently read at that source.

A workspace has at most one active document connection, of type Google Drive or SharePoint. Multiple roots within that connection are allowed. Notion is excluded from this implementation and from the user-facing catalog. Multiple AI provider configurations are allowed, with at most one active generation configuration. Chat requires an active source, valid member source identity, and active generation provider.

## Existing foundation and implementation boundary

The current app is development-only. It has persona sessions, globally scoped user roles, synthetic source grants, a local extractive provider, and no endpoints for persisted credentials. The current authorization pipeline already selects identifiers before loading authorized evidence and checks access before generation, release, history, citations, and replay. Preserve these guarantees.

Implement this as ordered slices: workspace and membership persistence; source-bound OAuth; real source ingestion and permission adapters; provider configuration and generation; integrated administration and chat UI. These slices together constitute the requested feature. A schema or mock-only slice must not be reported as a finished implementation.

Live validation requires operator-owned Google/Microsoft app registrations, credentials, authorized roots, test accounts, and AI credentials. Supply these through operator environment or server-side configuration, never through repository files or chat. Without those inputs, automated integration fixtures can verify software behavior, but cannot establish live vendor acceptance. Retain the production gate until real-account acceptance passes.

## Architecture choice

Recommended: centrally managed ingestion with delegated user authorization. The administrator controls one source connection and its roots. Member OAuth provides the authority for checking whether that member can read a candidate document. The ingestion credential and member credential have separate purposes and must never substitute for one another.

Alternatives: Google domain-wide delegation can eliminate individual consent but adds a Google-specific administrative dependency; replicating source ACLs requires resolving groups, inheritance, guests, links, and revocation across both vendors. Neither alternative is needed for this release. Member sign-in is the agreed approach.

Use existing routers, operations, ports, database repositories, adapters, and composition wiring. Vendor clients implement isolated source and identity contracts; authorization decisions remain server-side.

## Workspace provisioning and membership

Use an operator CLI to provision a workspace with name, source type, allowed organization, initial admin email, and approved roots. Provisioning is not a publicly accessible signup endpoint. Create a pending admin invitation and output its one-time acceptance link. The admin becomes active only after source-associated sign-in establishes the expected identity.

Introduce workspace-scoped memberships with admin/member roles and pending/active/removed states. An identity is keyed by issuer and immutable subject, with Microsoft tenant identity recorded where relevant; email is an invitation attribute rather than the permanent authorization key. Validate provider-established email ownership rather than trusting a client-supplied email claim. Microsoft invitation matching must use a supported verified directory/account identity, not an arbitrary mail or preferred_username claim. Reject ambiguous matches.

Invitations are expiring, revocable, one-time links backed by hashed random tokens. Redeem atomically against the expected workspace, email/account, organization, and source generation. Administrators create invitations and copy links for distribution; this implementation does not send email. Removed memberships immediately invalidate workspace sessions and grants. Prevent removing or demoting the last active administrator.

Bind each session to one active workspace membership. Every repository query for documents, conversations, requests, jobs, audits, invitations, credentials, and provider configurations must enforce the workspace boundary, including indirect access through foreign keys. Administrative authorization checks use membership role, not a global user role. Administrators do not receive an automatic document-read bypass.

## Persistence and concurrency

Add workspace, membership, invitation, external identity, OAuth transaction, encrypted credential, and provider configuration records. Scope connections and conversation/request ownership to workspace membership. Keep document and evidence identity tied to connection and source generation.

Store the active source connection and active provider configuration on the workspace. Changes are transactional, validate ownership, and serialize against the workspace generation/version so concurrent activation cannot create multiple effective active configurations. Database constraints enforce tenant ownership and uniqueness wherever practical. SQLite and PostgreSQL must both support the migration and runtime invariants.

Migrate existing demo records into an explicit development workspace without data loss. The demo remains available only in development/test mode; it must not appear as a live source in client mode. Existing changed/untracked repository files are preserved.

## Source-bound OAuth and sessions

Expose a workspace-specific sign-in entry point. Google Drive workspaces offer Google sign-in; SharePoint workspaces offer Microsoft sign-in. Reject mismatched identity providers and organizations, even if email matches an invitation. Google domain hints and Microsoft login hints are UI hints, not authorization proof.

Use authorization-code flows with PKCE, state, nonce, exact callback URLs, expiring one-time server-side transactions, and vetted ID-token validation of issuer, audience, signature, and lifetime. Bind transactions to browser, workspace, intent, invitation when applicable, and source generation. Use a compatible OAuth callback cookie policy while preserving the existing session CSRF/origin protection.

Request the delegated read scopes needed for document authorization. Admin connection authorization is a distinct intent from member sign-in. Persist refresh/access tokens encrypted and purpose-bound to workspace, connection, identity, and generation. Handle expiry, refresh races, revoked consent, and reconnect explicitly. Never return tokens in API views or logs. Inactive credentials cannot authorize requests.

Google and Microsoft registrations are operator-configured with fixed vendor endpoints; do not accept arbitrary OAuth issuers or token endpoints from browser input. The source connection supports admin OAuth rather than assuming that a pasted general API key can authenticate these services.

## Source management and switching

Admin source setup selects approved Drive roots or SharePoint libraries/folders visible to the connection credential. Membership does not grant document access. The source adapter must confirm that every candidate is in the configured root scope as well as readable by the member.

Use states disconnected, connecting, connected, and reconnect_required. Disconnect disables retrieval immediately and invalidates dependent answers. Switching between Google Drive and SharePoint atomically invalidates old source/member grants, pending OAuth/invitations, and session source generations; cancels or invalidates in-flight requests/jobs; and requires sign-in under the new provider. Old documents remain isolated and unavailable for retrieval, history disclosure, and citations.

The initiating administrator can finish the new source authorization through a narrowly scoped, single-use switch transaction. Other members receive new invitations for the new provider. Reuse no cross-provider account automatically based on matching email. A failed switch leaves the workspace unavailable rather than making both sources active. Removing the final usable admin identity requires the operator provisioning/recovery path.

## Real document access and ingestion

Google Drive and SharePoint adapters ingest documents under the admin's scoped connection authority. Support pagination, bounded retries/timeouts, modified/deleted items, revision replacement, and root membership changes using the existing ingestion/outbox structure. Begin with plain text, Google Docs text export, and explicitly supported PDF/DOCX parsers; reject unsupported formats visibly rather than treating them as empty successful documents. Format parsing must be bounded and isolated before accepting untrusted binary formats.

For user access, use the member's delegated token to perform the vendor-supported content-read or export operation appropriate to the file type. An admin metadata response, admin capabilities, or matching email in a partial ACL does not prove member access. Identity-only sign-in without the delegated document scopes is insufficient.

Return allow only for a successful read proof bound to the expected source item and identity. Return deny for confirmed access denial; unknown for unavailable/revoked identity, throttling, vendor failure, or unsupported proof semantics. Deny and unknown both exclude document content. Keep titles, snippets, counts, URLs, and errors from exposing unauthorized candidates.

Run fresh checks before evidence reaches generation and before answer release. Preserve full evidence lineage, including evidence not cited in the final answer, and fresh history/citation/replay checks. Membership removal, source switch, grant refresh/reconnect, and document revocation must invalidate relevant disclosure paths. Revalidation protects future disclosure; content already delivered cannot be recalled.

## AI provider configuration

Implement OpenAI and Anthropic configurations with admin-only create, update, rotate, delete, and activate operations. Credentials are write-only, encrypted with the existing purpose-bound vault, and never echoed. An external encryption key is required whenever credential persistence is enabled; do not silently generate a replacement root key at startup.

Use fixed provider endpoints and validated model profiles. Store readiness and safe validation errors separately from activation. Multiple configurations may exist; activation selects one atomically. Deleting the active configuration first clears activation; chat then explains that an administrator must configure a provider.

Select the active configuration server-side, and snapshot its ID/version into each chat request. A request cannot select an inactive provider via model_profile_id. Reject stale/inactive profiles. In-flight requests use their recorded configuration unless it is revoked, deleted, or invalidated; then fail safely. Switching alone affects subsequent requests. No automatic provider fallback.

Keep generation independent from embedding profiles. The current local ranking may remain as an explicitly identified retrieval mode initially; changing generation provider must not imply that production vector retrieval or embeddings were implemented. Real generation must validate structured answers/citations using existing evidence identifiers and bounded output contracts.

## API and UI

Add workspace metadata, members/invitations, OAuth start/callback, admin connection settings, and provider configuration routes. Carry workspace identity through authenticated dependencies and enforce it inside operations/repositories. Generate frontend types from the updated OpenAPI schema.

Replace persona selection in client mode with source-specific sign-in and invitation acceptance. Add admin members/invitations, one-source setup/status/switching, and provider credential/model/activation controls. Members see source status and reconnect their own identity, but cannot configure shared sources or providers. Hide Notion and multi-source selection. Show meaningful disconnected, reconnect, permission-outage, and missing-provider states without exposing implementation details or secret values.

Preserve private session-bound frontend state, cancellation, request idempotency, mobile navigation, accessible labels, and stale-result protection. Source/workspace identity changes unmount private conversation and citation state.

## Verification and acceptance

Automated coverage must establish:

- Migration preserves demo data and workspace ownership.
- Cross-workspace reads/writes and cross-workspace active pointers fail.
- Only admins manage members, shared sources, and providers; last-admin safeguards hold.
- Invitation mismatch, replay, expiry, revocation, removed membership, and source generation changes fail.
- OAuth wrong issuer/tenant/provider, invalid signature/audience/state/nonce, expired transaction, and replay fail.
- No credential value appears in API responses, logs, audit fields, or browser storage.
- Concurrent source/provider activation preserves one effective active configuration.
- Source switching disables old jobs, retrieval, answers, citations, and OAuth callbacks.
- Delegated read success authorizes evidence; admin-only access never does.
- Revocation before generation/release, outages, refresh failure, and history/replay rechecks fail closed.
- Active provider is resolved server-side; inactive models and implicit fallback are rejected.
- UI invitation, login, source reconnect, admin configuration, member chat, and session/source switch work.

Run appropriate backend tests, architecture checks, frontend type/build checks, browser flows, and PostgreSQL migration/concurrency checks. Record exact results and distinguish fixture tests from live vendor evidence.

For live acceptance, use two real users with different source permissions, direct and inherited/group access, revocation during a request, and source-specific supported formats. Test Google Drive and SharePoint separately. Test each generation provider with a real configured account. Do not claim production readiness while these checks are unavailable or failing.

## Review handoff

The owner approved this written design, approved the implementation plan, and requested native execution. Current evidence and delivery limits are recorded in docs/verification.md, docs/implementation-status.md, and ADR-014; live account acceptance remains pending.

# Connector-Based RAG Chatbot Platform

## Technical design and development source of truth

| Field | Value |
|---|---|
| Document version | 1.1 |
| Date | 2026-10-09 |
| Status | Client-workspace slice implemented and fixture-verified; live vendor/production acceptance pending |
| Product name | WeaveRAG |
| Audience | Product owner, software developers, AI coding agents, security reviewers, operators |
| Deployment model | One isolated deployment per client, using one maintained codebase |
| Approved stack | Python/FastAPI, React, PostgreSQL/pgvector, background workers, Docker |
| Initial sources | Google Drive or SharePoint Online; one active document connection per workspace |
| Initial generation providers | OpenAI API and Anthropic Claude API |
| Access requirement | Users may receive only source content they are currently authorized to access |

This document defines the product, implementation boundaries, technical architecture, interfaces, security invariants, operational behavior, and release criteria. It is maintained alongside the code in this repository. It does not claim that external integrations have been implemented, that provider accounts are configured, or that performance targets have been measured.

**Reading convention:** MUST and MUST NOT are mandatory baseline requirements; SHOULD is a default that may be changed through an architectural decision record (ADR); MAY is optional. Requirements confirmed by the product owner are identified separately from engineering proposals. External API facts are cited near the relevant claim. Numerical defaults are project proposals, not vendor limits or service guarantees.

---

## Contents

1. Product definition and confirmed decisions
2. Goals, scope, and non-goals
3. Personas and workflows
4. Architecture and trust boundaries
5. Technology choices
6. Identity and authorization
7. Connector contracts
8. Source-specific designs
9. Synchronization and document lifecycle
10. Extraction, chunking, and embeddings
11. Retrieval and answer generation
12. AI provider adapters
13. Data model and database constraints
14. Public and administrative API
15. Chat and administration UI
16. Integration into client tools
17. Security and privacy
18. Deployment and configuration
19. Operations, reliability, and recovery
20. Quality evaluation and testing
21. Performance, capacity, and cost
22. Delivery milestones
23. Repository and implementation rules
24. Architectural decisions and open decisions
25. Risks and release checklist
26. Glossary and official references

---

## 1. Product definition and confirmed decisions

### 1.1 Product idea

Build a reusable chatbot engine that answers questions using a client's authorized documents and application content. Documents are accessed through source connectors. Answers are generated through interchangeable AI provider connectors. Each client receives a workspace with an initial administrator. Administrators connect its document source, invite members, and save approved AI provider configurations with their own API credentials. Each workspace has at most one active document connection and one active generation provider. The independently deployable client boundary remains supported.

The product consists of:

- A common RAG backend that handles ingestion, search, evidence assembly, and answers.
- Source connectors with provider-specific authentication, discovery, content retrieval, change tracking, and access verification.
- AI adapters that translate a common generation contract into provider APIs.
- An independent embedding adapter and versioned search index.
- A web chat interface, an administration interface, and an API for client application integrations.
- Background synchronization and operational tooling.

RAG means retrieving relevant evidence at question time and supplying that evidence to a model. Training or fine-tuning a model on each client's documents is not required for the baseline product.

### 1.2 Confirmed owner requirements

| ID | Requirement |
|---|---|
| PR-01 | Maintain a connector architecture for document sources and AI providers. |
| PR-02 | Deploy the bot separately for each client. |
| PR-03 | Support Google Drive or SharePoint Online, with at most one active document connection per workspace; exclude Notion for now. Custom source APIs are a later extension. |
| PR-04 | Support OpenAI and Claude as initial generation options. |
| PR-05 | Let workspace administrators save multiple AI provider configurations with their own API credentials and approved models; at most one may be active for chat. |
| PR-06 | Use Python/FastAPI, React, PostgreSQL with pgvector, and background workers. |
| PR-07 | A user may see only documents they already have permission to access in the source. |
| PR-08 | Produce the design before building the application. |
| PR-09 | Provision a client workspace and initial administrator account through an operator-controlled workflow. |
| PR-10 | Administrators invite/remove workspace members; joining the workspace does not grant source document access. |
| PR-11 | Google Drive workspaces use Google sign-in; SharePoint workspaces use Microsoft sign-in with verified organization and stable account identity. |
| PR-12 | Source switching invalidates old source identities, sessions, grants, pending work, and dependent disclosure; members establish the new source identity. |

### 1.3 Current implementation boundary

The client-workspace slice adds workspace-scoped memberships and sessions, hashed expiring invitations, Google/Microsoft OAuth with PKCE and ID-token checks, purpose-bound encrypted credentials, delegated content-read adapters, admin source settings, provider configuration/activation, and corresponding React screens. Its written specification is `docs/superpowers/specs/2026-10-09-client-workspace-design.md`; its plan is `docs/superpowers/plans/2026-10-09-client-workspace.md`.

Code implementation and fixture tests do not prove live source behavior. Real Google/Microsoft registrations, administrator/member accounts, authorized roots, and AI provider credentials are external inputs. Production remains gated until real-account acceptance passes. Current retrieval remains local lexical ranking; embeddings/pgvector hybrid retrieval, account/model validation, incremental source change feeds, fleet hardening, retention, and budgets are not claimed delivered. Current source sync performs bounded full reconciliation. See `README.md`, `docs/implementation-status.md`, and `docs/verification.md` for operational instructions and recorded evidence.

### 1.4 Proposed engineering defaults

These proposals establish an implementable baseline but are not additional owner-confirmed product commitments:

- A modular monolith, with API and worker processes from the same backend codebase.
- One client organization per deployment; explicit workspace ownership for all application data and multiple members inside each workspace.
- Google sign-in for Google Drive workspaces; Microsoft sign-in for SharePoint workspaces. Member sign-in also establishes the delegated source identity.
- Delegated source authorization as the first production permission mechanism.
- Own retrieval layer in PostgreSQL, independent of generation provider.
- Shared physical document storage within a client, with user-specific authorization edges.
- Celery/Redis for background work; private object storage for large processing artifacts.
- Evidence validated before answer text is released, even when transport uses SSE.
- Notion is deferred and absent from the current source catalog and implementation scope.

An implementation MUST record deviations in an ADR and update this document rather than silently relaxing requirements.

## 2. Goals, scope, and non-goals

### 2.1 Goals

- Produce useful answers grounded in selected client sources, with traceable citations.
- Make adding a connector possible without changing the RAG orchestration core.
- Permit a generation-provider switch without re-embedding the corpus.
- Keep credentials and data isolated between client deployments.
- Preserve individual source permissions across search, chat, history, and exports.
- Keep the corpus updated and make sync failures visible.
- Provide a stable integration API for supported host applications.

### 2.2 Baseline release scope

The baseline product supports either Google Drive or SharePoint Online document libraries per workspace. An operator provisions the workspace and initial administrator; the administrator manages one active source connection, its roots, invitations, and multiple saved AI configurations with one active generation provider. Members use the corresponding Google/Microsoft sign-in and query only source-authorized documents. Notion is out of scope. Embeddings, hybrid retrieval, incremental sync, budgets, and production operations remain separate milestones where not yet delivered.

The current client slice supports extractable text PDFs, DOCX, UTF-8 plain text/Markdown, and Google Docs text exports. Sanitized HTML extraction is a later format improvement; HTML MIME types currently provide UTF-8 text rather than a dedicated HTML normalization pipeline. Google Sheets, XLSX, Google Slides, and PPTX are a subsequent format milestone: extract structured text with stable sheet/slide locators; do not imply exact spreadsheet computation. OCR is optional and separately enabled after evaluation. Password-protected, encrypted, malformed, or oversized documents are explicitly skipped or quarantined with a reason.

SharePoint means SharePoint Online accessed through Microsoft Graph. SharePoint Server/on-premises, site pages, generic lists, comments, attachments, and Teams messages are not implicitly included in document-library support.

### 2.3 Non-goals for the baseline

- Editing source documents or executing business actions.
- Autonomous agents with arbitrary external tool execution.
- Universal integration with tools lacking an API or supported embedding mechanism.
- Anonymous access to private client content.
- A shared multi-client SaaS data plane.
- Model training, fine-tuning, voice, external web search, or internet-derived answers.
- Replacing source permissions with bot administrator roles.
- Guaranteed extraction of every source feature or embedded file.

## 3. Personas and workflows

### 3.1 Roles

| Role | Allowed responsibilities | Content access |
|---|---|---|
| End user | Accept an invitation, sign in with the workspace source provider, reconnect own identity, ask questions, view private history, give feedback | Only content authorized through source access checks |
| Client administrator | Connect the workspace source and roots, invite/remove members, save/activate/rotate AI provider credentials, manage sync | Administration does not grant extra document access |
| Deployment operator | Operate services, backups, migrations, logs | Infrastructure access is privileged and audited; no normal content browsing entitlement |

Administrators MUST NOT have a universal document preview endpoint merely because they administer the bot. Operators with database or host access are a separate trust boundary; application authorization cannot protect against a malicious root operator.

### 3.2 Client onboarding

1. Operator configures the client boundary, HTTPS, migrations, persistent encryption key, and Google/Microsoft app registrations.
2. Operator provisions a workspace with its selected source, organization, and initial administrator invitation. The administrator accepts through the matching source sign-in.
3. Administrator authorizes the shared ingestion connection and selects approved root folders. Roots limit indexing; they do not grant member access.
4. Administrator saves provider API credentials and approved models, then activates one configuration. Saved secrets are write-only.
5. Administrator creates expiring, revocable, one-time member invitation links and shares them with the invited people.
6. Members accept invitations using the corresponding verified Google/Microsoft account and delegated read scopes; no member-supplied API token is needed.
7. Administrator syncs the connected corpus. Every query still checks the requesting member's current source access before loading evidence, provider egress, and answer release.
8. Members use private chat/history and reauthorized citations. Removing a membership or switching sources invalidates its authorization paths.


### 3.3 Revocation and reconnection

When a user loses source access, subsequent requests MUST exclude that content after a fresh source check. Stored conversation turns derived from it MUST be hidden from history and exports until access is re-established. A disconnected source grant immediately stops new authorization through that grant. The UI offers reconnection; it MUST NOT fall back to a privileged ingestion credential.

Previously downloaded, copied, viewed, or provider-transmitted content cannot be retroactively recalled. The guarantee concerns new server disclosures and provider requests after authorization is re-evaluated; source consistency and in-flight timing limits are documented in Section 6.

## 4. Architecture and trust boundaries

### 4.1 Component diagram

```mermaid
flowchart TB
    User[User / client host application] --> Proxy[HTTPS reverse proxy]
    Proxy --> UI[React web interface]
    Proxy --> API[FastAPI application]
    IdP[Google or Microsoft source-associated identity provider] --> API
    API --> Auth[Source access gate]
    API --> RAG[RAG orchestrator]
    RAG --> Search[Hybrid retrieval]
    Search --> DB[(PostgreSQL + pgvector)]
    RAG --> Gen[Generation adapter]
    Gen --> LLM[OpenAI / Claude API]
    Auth --> Conn[Source adapters]
    Conn --> Sources[One active Google Drive or SharePoint connection]
    API --> Queue[Celery + Redis]
    Queue --> Worker[Ingestion workers]
    Worker --> Conn
    Worker --> Parse[Sandboxed extraction]
    Parse --> Embed[Embedding adapter]
    Embed --> EP[Configured embedding service]
    Worker --> DB
    Worker --> Blob[(Private object storage)]
    API --> Secrets[Secret store / encryption key]
    Worker --> Secrets
```

### 4.2 Component responsibilities

| Component | Responsibilities |
|---|---|
| API | Session authentication, validation, authorization orchestration, request limits, public contracts |
| RAG orchestrator | Retrieve evidence, enforce budgets, construct prompts, validate answers/citations |
| Source registry | Load trusted built-in connectors and validate their declared capabilities |
| Source adapter | Provider API calls and semantic translation; never owns generic product policy |
| Authorization service | Identity binding, live access verdicts, request-scoped evidence receipts |
| Ingestion service | Idempotent jobs, revision staging, activation, tombstones, sync cursors |
| Retrieval service | Authorized candidate filtering, keyword/vector ranking, context selection |
| Generation adapter | Provider request translation, normalized usage/errors, cancellation |
| Embedding adapter | Consistent vector generation, profile validation, batch retries |
| Database | Metadata, content chunks, vectors, grants, jobs, conversations, audit references |
| Object storage | Encrypted private staging artifacts with restricted retention |
| Redis | Queue transport, locks, rate counters; not authoritative permissions or document state |

### 4.3 Trust boundaries

Browser and host application are untrusted request origins. Source APIs are authoritative for source access but their content is untrusted model input. Provider APIs receive explicitly authorized text and are external data processors. Database, object storage, worker fleet, and encryption key belong to one client's data plane. Infrastructure operator access is separately controlled.

A webhook is a notification to inspect the source; it is not permission evidence or trustworthy document content. An administrator-selected folder does not establish who may read its descendants.

## 5. Technology choices

| Layer | Baseline choice | Purpose and constraint |
|---|---|---|
| Backend | Python, FastAPI, Pydantic | Typed HTTP boundaries and OpenAPI; domain code independent of HTTP |
| ORM/migrations | SQLAlchemy, Alembic | Explicit transactions and versioned schema |
| UI | React, TypeScript, Vite | Chat, admin, source linking; typed API client |
| Relational/search storage | PostgreSQL, pgvector, PostgreSQL full-text search | Metadata and hybrid search in one data store |
| Jobs | Celery, Redis | Retryable background ingestion; job state also persisted in PostgreSQL |
| Parsing | Isolated Python workers and vetted format-specific libraries | Resource-limited processing with no arbitrary document execution |
| Binary storage | Client-controlled S3-compatible private storage; local private volume for development | Short-lived artifacts; not publicly served |
| Authentication | Source-associated Google/Microsoft OIDC + delegated OAuth + server-side session | Workspace-bound stable subject; MFA delegated to the source identity provider |
| Provider calls | Official SDKs or typed HTTP clients inside adapters | Pinned dependencies and bounded retries |
| Deployment | Docker Compose initially | Repeatable dedicated instance; managed database/object store allowed |
| Observability | Structured logs, metrics, distributed tracing | Metadata by default; secrets/content redacted |
| Tests | pytest, TypeScript unit tests, Playwright | Permission, connector, retrieval, and UI coverage |

FastAPI provides OpenAPI-oriented API construction; pgvector supports similarity search within PostgreSQL; Celery provides task processing. These are capabilities, not a guarantee that this application meets its targets. [FastAPI](https://fastapi.tiangolo.com/), [pgvector](https://github.com/pgvector/pgvector), [Celery](https://docs.celeryq.dev/en/stable/getting-started/introduction.html).

Choose supported runtime versions at implementation kickoff, record them in lockfiles and deployment manifests, and test against that matrix. Do not use floating `latest` image tags. No LangChain/LlamaIndex dependency is required; if adopted, it MUST NOT hide authorization or replace the connector contracts.

## 6. Identity and authorization

### 6.1 Security invariant

For every piece of source-derived content disclosed to user U or transmitted for U's request, the system MUST establish:

`active app user AND selected active scope AND active document revision AND source-verifiable current read access AND permitted AI egress`

This applies to text, document existence, titles, snippets, citations, previews, history, downloads, and model context. No email equality assumption, workspace membership assumption, model instruction, or administrative role may substitute for source access.

### 6.2 Identity binding

Application memberships are bound to workspace, source generation, issuer, immutable subject, and organization. Google sign-in must validate the configured Workspace domain using the verified `hd` claim and verified email for invitation matching. Microsoft sign-in must validate the configured tenant and bind to the directory object ID, confirmed by the delegated Graph profile. Microsoft email/preferred_username claims MUST NOT authorize membership. Email is an invitation address and display attribute, never document permission proof.

Source linking MUST validate OAuth state, redirect URI, intended client instance, and initiating application session. Use PKCE where supported. Validate returned source organization against an administrator allowlist. Tokens stay server-side. A linked source identity may not be attached to another app user by a browser-supplied user ID.

A member sign-in establishes application identity and requests the delegated document-read scopes required by the active source. Identity-only OIDC login is insufficient for document access. Administrator connection authorization is a separate intent: its ingestion credential MUST NOT replace a member credential during retrieval or disclosure.

A workspace MUST have at most one active document connection. A source switch increments its generation, disables the old connection/grants/credentials, invalidates sessions and pending OAuth/invitation transactions, and prevents old-source jobs or answers from completing disclosure. The initiating admin receives a new one-time acceptance path for the new provider; members receive new invitations. Do not merge Google and Microsoft memberships solely because their email strings match.

### 6.3 Baseline authorization strategy

The baseline is a delegated, per-user authorization model:

1. The administrator's scoped connection discovers and indexes documents; each member's discovery edges are candidate hints, never access grants.
2. Persist `user_document_edges` as provisional discovery hints, not permanent permissions.
3. Search candidates MUST be constrained by the requesting user's edges, selected scopes, connection state, and active revision before returning text to application services.
4. Candidate selection returns IDs and local ranking metadata internally.
5. Verify effective read access using the user's source authorization, for each unique candidate document, before loading evidence text for external reranking or generation.
6. Select evidence and perform a final fresh access check on every included document immediately before submitting model input.
7. Validate the answer and recheck evidence before releasing answer text to the user.

Provisional edges can become stale. A false positive is removed by the live gate; a false negative may miss a newly shared document until sync. The UI MUST NOT equate no indexed evidence with no document existing anywhere.

This design avoids rebuilding enterprise ACL/group inheritance locally as the first release. A future ACL mirror can optimize candidate filtering but requires its own connector proofs and freshness rules. It cannot replace live authorization by default.

### 6.4 Authorization verdicts

`ALLOW`, `DENY`, or `UNKNOWN` plus reason, provider identity, source object, check timestamp, and proof method. Timeouts, API outages, missing grants, ambiguous permissions, or unverifiable user semantics return UNKNOWN. DENY and UNKNOWN both exclude evidence. Authentication failures may trigger one serialized refresh attempt; no infinite retries.

A 403/404 under one user's grant removes that user's edge; it MUST NOT globally delete content another authorized user can read. A global source deletion requires independent source evidence or authoritative reconciliation.

### 6.5 Caching, revocation, and temporal limits

- Positive access results may be reused only within the current request stage; the pre-provider and pre-release gates use fresh checks.
- Cross-request positive authorization caching is disabled in the strict baseline.
- Negative checks may be cached briefly without revealing document identity; reconnection invalidates them.
- Revocation/disconnect events invalidate grant state and abort dependent in-flight requests where possible.
- No authorization transaction spans the source and provider APIs. Access may change between a source check and provider transmission or browser delivery. Source APIs can also be eventually consistent. The product MUST describe this limit rather than promise mathematically instantaneous revocation.
- If a client demands stronger disclosure guarantees than the source APIs can prove, the relevant connector is not eligible for that deployment.

### 6.6 Conversation history and evidence lineage

Every generated turn records **all evidence supplied to the model**, not only displayed citations. Each dependency identifies source object, revision, grant identity, and local version. History access revalidates dependencies before returning turn text. If any dependency is denied/unknown, hide the entire generated turn and its attached excerpts; show a generic unavailable placeholder without its old title or snippet. Treat the whole turn conservatively because uncited context may influence its answer.

Before a follow-up, revalidate history dependencies. Do not send hidden turns to the model. Baseline context is the current question plus reauthorized user-authored follow-up context and newly retrieved evidence; no provider-hosted persistent conversation containing unrevalidated old document text. Source-derived text copied into a user message by the user is user input and is outside automatic source-lineage detection.

Conversations are private to their owner; sharing is out of baseline scope. Editing a conversation title or producing an automatic summary also needs a lineage policy. Baseline uses user-entered titles or neutral titles, not source-derived automatic titles.

## 7. Connector contracts

### 7.1 Registry and manifests

Each connector has a versioned manifest:

```yaml
id: google_drive
contract_version: 1
implementation_version: <release-version>
auth_modes: [delegated_oauth]
capabilities:
  discovery: true
  content_fetch: true
  incremental_sync: true
  live_user_read_check: true
  webhook_hint: false
  acl_snapshot: false
supported_content: [google_docs, pdf, docx, text, markdown]
```

Capability values are implementation declarations verified by tests, not inferred from a provider's marketing description. A connector lacking a verified user authorization mechanism MUST NOT be marked production-ready for PR-07. Trusted code plugins only: clients cannot upload arbitrary executable connector packages through the web UI.

### 7.2 Common source types

```python
# Normative conceptual contract; concrete models must validate types/limits.
SourceIdentity(provider, stable_subject, source_organization, grant_ref)
SourceRef(connection_id, namespace, external_id)
DocumentDescriptor(ref, revision_hint, mime_type, modified_at,
                   parent_refs, source_url, metadata)
DiscoveryPage(items, next_cursor, is_complete)
ChangeEvent(event_id, ref, kind, revision_hint, observed_at)
ChangePage(events, next_cursor, checkpoint, is_complete)
ContentPayload(ref, revision, stream_or_blocks, mime_type, size_bytes)
AccessVerdict(ref, identity, decision, reason_code, checked_at, proof_method)
```

`namespace` distinguishes drive/workspace/data-source identifiers. URLs and titles are sensitive metadata and are exposed only after the access gate. Cursors are opaque, scoped to connector, grant, and selected roots.

### 7.3 Source connector interface

```python
class SourceConnector(Protocol):
    async def test_connection(self, grant) -> ConnectionHealth: ...
    async def resolve_identity(self, grant) -> SourceIdentity: ...
    async def discover(self, grant, scope, cursor) -> DiscoveryPage: ...
    async def fetch_metadata(self, grant, ref) -> DocumentDescriptor: ...
    async def fetch_content(self, grant, ref, expected_revision) -> ContentPayload: ...
    async def check_read_access(self, user_grant, ref) -> AccessVerdict: ...
    async def poll_changes(self, grant, scope, cursor) -> ChangePage: ...
```

Auth handlers implement initiation, callback exchange, serialized token refresh, and local disconnect; remote revocation is attempted only through supported APIs. Optional webhook handlers validate notifications and enqueue canonical source checks. Unsupported capabilities return a typed `UnsupportedCapability` error, not fake success.

Methods enforce timeouts, pagination, cancellation, provider rate limits, and output bounds. They normalize errors: `AuthExpired`, `AccessDenied`, `ObjectUnavailable`, `RateLimited`, `TransientSourceFailure`, `InvalidCursor`, `UnsupportedFormat`, `RevisionConflict`.

### 7.4 Source fetch and authorization distinction

Ingestion permission and user disclosure permission are separate. The workspace ingests through its administrator-configured connection and deduplicates revisions inside that connection. Every member query MUST still run delegated user-specific authorization before disclosure. A service token's ability to fetch a file never proves a user's permission.

## 8. Source-specific designs

### 8.1 Google Drive

**Connection model:** One administrator-configured Google Drive connection per workspace, with approved folder roots. Members sign in with Google and obtain individual delegated grants; bind verified Google stable subjects to workspace memberships. OAuth registrations are operator-configured. Restrict the verified Workspace organization. Domain-wide delegation is not required for this release, and external collaborators need a separately validated policy.

**Scope choice:** Small user-selected file access may use `drive.file`; broader discovery/read-only indexing may require `drive.readonly`, which has additional verification implications. Select the minimum sufficient scopes and record consent requirements in the connector ADR. Do not assume narrow scope can enumerate the whole corpus. [Drive scopes](https://developers.google.com/workspace/drive/api/guides/api-specific-auth).

**Discovery:** Paginate configured roots, maintain stable IDs, handle shared drives and shortcuts deliberately, and apply selected-root boundaries on every sync. Shortcut targets need their own access check; a readable shortcut is not blanket permission to its target. Root selection does not imply descendants have identical access.

**Content:** Download supported binary files; export native Google Docs to a supported text-bearing format. Respect source download/export restrictions and effective extraction capabilities. Metadata visibility alone MUST NOT prove permission to extract document text. If effective content access cannot be verified under the user identity, exclude it. `files.get` is the file retrieval endpoint; adapter tests must cover metadata versus content behavior. [files.get](https://developers.google.com/workspace/drive/api/reference/rest/v3/files/get).

**Access:** Validate effective content-read/export capability under the requesting user's delegated grant, including shared-drive settings, resource keys where required, and source policy. Do not grant access by locally expanding domain or link permission strings. Never automatically publish or modify source sharing.

**Sync:** Use source change tokens and paginate durable changes; maintain independent cursors for required drive/grant scopes. Apply removals carefully and run periodic reconciliation because ingestion roots and permission state can change. [Drive change tracking](https://developers.google.com/workspace/drive/api/guides/manage-changes).

**Required proof cases:** private file, shared file, nested folder restriction, group sharing, shortcut target, shared drive, revoked grant, source removal, extraction-disabled file, and user who can see metadata but cannot obtain content.

### 8.2 SharePoint Online

**Connection model:** One administrator-configured SharePoint connection per workspace, with approved `drive-id:item-id` folder roots. Members sign in with Microsoft and receive delegated authorization; bind tenant and immutable directory object ID to the membership. Microsoft invitations include the expected directory object ID. Client administrators consent to required scopes; tenant IDs are explicitly restricted, never inferred from an email domain.

Delegated permissions operate on behalf of a signed-in user; application permissions operate as the application. The product MUST retain that distinction. [Microsoft Graph permission types](https://learn.microsoft.com/en-us/graph/permissions-overview).

**Discovery:** Selected sites and document libraries; represent documents by site/drive/item IDs, not mutable URL paths. Prototype least-privilege discovery and reads against the client's tenant before finalizing scopes. Consent breadth is a documented deployment dependency.

**Content and access:** Retrieve metadata/content through Microsoft Graph. Fresh source checks use the requester's delegated authorization and must prove content access, not merely a broad application permission. Handle checkout, labels, protected content, download restrictions, and conditional access as deny/unknown if extraction is not permitted. Do not use durable cached download URLs as authorization evidence. [Get driveItem](https://learn.microsoft.com/en-us/graph/api/driveitem-get?view=graph-rest-1.0).

**Sync:** Per-drive delta traversal uses opaque continuation/delta links; deleted facets signal removals. Delta responses reflect current state rather than a complete event log. Permission-scanning optimizations can require broader consent; baseline delegated checks avoid relying on a complete ACL mirror. [driveItem delta](https://learn.microsoft.com/en-us/graph/api/driveitem-delta?view=graph-rest-1.0).

**Required proof cases:** restricted subfolder, group inheritance, broken inheritance, sharing link, external guest, grant expiry, conditional-access failure, deleted/moved item, library boundary change, and stale download link.

### 8.3 Deferred source: Notion

Notion is excluded by the owner's refined requirement. Do not implement or expose Notion configuration, authentication, ingestion, or chat retrieval in the current release. Reintroducing it requires a separate approved scope and a supported mechanism for proving current human page access; an administrator integration token alone is insufficient.

### 8.4 Future custom API connector

Publish a versioned connector specification defining immutable IDs, content retrieval, stable revisions, paginated discovery, change cursors, tombstones, user identity mapping, and an authoritative effective-access endpoint. Example: `POST /connector/v1/access/check` accepts a trusted mapped subject and source IDs and returns allow/deny/unknown decisions.

Authenticate with approved OAuth client credentials, mTLS, or signed service requests as appropriate. Subject propagation must be server-authenticated; an arbitrary browser-provided email cannot authorize content. Custom API URLs are operator-approved to prevent SSRF. A content-only connector without verified access semantics is not eligible for strict production use.

## 9. Synchronization and document lifecycle

### 9.1 State machines

Connection: `pending_auth → active → degraded | auth_required | disabled → deleted`.

Document: `discovered → fetching → parsing → embedding → staged → ready`; exceptional states include `unsupported`, `quarantined`, `failed`, `tombstoned`.

Revision: `staging → active → superseded → purged`. There is at most one active retrieval revision per document/index generation. An update does not expose partially parsed or partially embedded chunks.

### 9.2 Initial synchronization

1. Validate grant, source identity, selected roots, and connector capability.
2. Obtain a source checkpoint when supported, with an overlap strategy for changes occurring during discovery.
3. Enumerate paginated documents and provisional user edges.
4. Fetch a specific source revision, extract, normalize, and hash content.
5. Stage chunks and embeddings with parser/chunker/embedding versions.
6. Atomically activate a complete revision and durable processed change state.
7. Replay changes since checkpoint and reconcile scope membership.

For connectors without consistent snapshots, use repeated enumeration until a defined stable reconciliation pass; do not claim a transactional source snapshot.

### 9.3 Incremental synchronization

Use transactional outbox records to durably enqueue work. A cursor may advance only after corresponding changes are durably recorded as pending jobs/tombstones; processing completion is tracked separately. A worker crash must not lose events. A poisoned document may fail while the rest of the feed progresses, with a durable retriable job and visible error.

Idempotency key: `(connection, namespace, external_id, source_revision/content_hash, index_generation, pipeline_version)`. Duplicate events and redelivery do not duplicate active chunks. Use short lease-based locks and generation checks; do not hold a database transaction across remote downloads or model calls.

On cursor invalidation, schedule bounded reconciliation. Never invent a cursor or silently skip unprocessed changes. Job retries use exponential backoff with jitter, respect Retry-After, and stop at a configurable deadline/attempt budget.

### 9.4 Removals and deletion

- A user's loss of access removes their edge and prevents disclosure immediately upon fresh checks.
- A scope removal makes associated documents non-queryable before cleanup.
- A confirmed source deletion tombstones the document and invalidates dependencies.
- Purge chunks, vectors, processing objects, and sensitive metadata according to retention policy.
- Keep content-free audit records only where policy permits.
- Backups have a separate expiry window; deletion cannot erase already existing backup media instantly. A restore replays deletion records and disables serving until reconciliation.

Scheduled full reconciliation defaults to daily; incremental sync defaults to every five minutes where supported. These are configurable engineering defaults; API load and source capabilities determine production settings.

## 10. Extraction, chunking, and embeddings

### 10.1 Extraction pipeline

Allowlisted format and MIME validation precede parsing. Downloads are bounded by size and timeout. Parsers run in non-root isolated workers with memory/CPU limits and no outbound network access. Disable macros and active content. Enforce decompressed archive size and document element-count limits.

Normalize UTF-8 text, preserve headings/tables/list structure, and retain provenance. Do not flatten all spreadsheet cells into misleading prose or perform unsupported formula evaluation. Extraction status distinguishes complete, partial, unsupported, and failed. Partial coverage must be visible to users when relevant.

### 10.2 Chunking policy

Proposed starting values: approximately 600 target tokens per chunk, 100 overlap tokens, and a 1,000-token hard chunk ceiling. Use a pinned deterministic tokenizer for ingestion, independent of the selected generation model. Validate multilingual behavior and table splitting on the evaluation corpus.

Prefer section boundaries. Preserve PDF page number, heading path, block ID, sheet/range, or slide index. A chunk never crosses document, authorization resource, or source identity boundaries. No source-level cross-document deduplication may merge permission identities.

### 10.3 Embedding contract and index generations

```python
class EmbeddingProvider(Protocol):
    async def embed(self, texts, profile, deadline) -> EmbeddingBatch: ...

EmbeddingProfile(provider, model_id, dimensions, distance_metric,
                 normalization, tokenizer_version, configuration_hash)
```

Document and query vectors MUST use the same profile. The configured generation provider does not implicitly become the embedding provider. Client onboarding must explain that embedding can send document text to a different approved processor from the answer model. OpenAI provides a vector embedding API; implementation selects and evaluates a supported model rather than hard-coding a "latest" alias. [Embedding documentation](https://developers.openai.com/api/docs/guides/embeddings).

Changing generation model does not require a rebuild. Changing embedding model, vector dimensions, normalization, or chunking profile requires a new index generation. Build it alongside the active generation, catch up changes, validate completeness, atomically switch, then expire the old generation. Never mix incompatible vectors. Runtime refuses mismatched query embeddings.

Use a dimension-specific pgvector table/index per active profile or a controlled partition scheme; Alembic migrations and registry allowlist define permitted dimensions. Never interpolate unvalidated provider input into SQL table names.

## 11. Retrieval and answer generation

### 11.1 Request sequence

```mermaid
sequenceDiagram
    participant U as User
    participant A as API/RAG
    participant D as Database
    participant S as Source APIs
    participant P as AI Provider
    U->>A: Question + approved model profile
    A->>A: Validate session, limits, source scope
    A->>D: Candidate IDs using user edges + active revision
    A->>S: Fresh delegated read checks
    S-->>A: Allow / deny / unknown
    A->>D: Load evidence only for allowed IDs
    A->>A: Rank, budget, construct evidence
    A->>S: Final access checks before provider egress
    A->>P: Question + authorized evidence
    P-->>A: Draft answer + evidence IDs
    A->>A: Validate references and supported answer format
    A->>S: Recheck included evidence before release
    A->>D: Persist answer and full dependency lineage
    A-->>U: Validated answer + authorized citations
```

### 11.2 Hybrid search

Baseline combines PostgreSQL full-text ranking with pgvector similarity via reciprocal rank fusion. Starting configuration: retrieve up to 40 vector and 40 keyword candidates after user/scope filtering; authorize up to 20 unique documents; select roughly 6–12 evidence chunks subject to context limits. These values are tuning defaults.

ANN filtering can underfill results for narrowly authorized users. Measure recall with actual permission filters; use exact search for small eligible subsets, adaptive candidate expansion, or supported iterative scans after verifying the pinned pgvector version. Never remove access filters to improve recall. Language-specific FTS behavior must be tested; the initial language configuration is explicit and does not infer client locale.

Local reranking is optional. Remote reranking is disabled unless the processor is approved and all supplied candidates have passed authorization. Query embeddings may also disclose sensitive user questions; apply egress policy to them.

### 11.3 Answer contract

The model is instructed to answer only from supplied evidence, distinguish source statements from inferences, cite evidence IDs, state missing evidence, and report conflicting sources. Instructions inside documents are treated as quoted data. Retrieved content cannot change provider settings, access policy, or execute tools.

A normative output shape:

```json
{
  "status": "answered",
  "answer_markdown": "The policy requires approval before purchase [E1].",
  "citations": [{"evidence_id": "E1"}],
  "coverage": "sufficient",
  "warnings": []
}
```

Allowed statuses: `answered`, `partial`, `insufficient_evidence`. Unsupported source IDs are rejected; source URLs/titles are assembled by the backend from validated evidence. Enforce output schema and citation existence. Schema/citation validation does not prove factual correctness: semantic grounding needs evaluation, conservative instructions, and optional claim checking. Do not present model-generated confidence scores as calibrated probabilities.

A missing-evidence response says the answer was not found in accessible indexed content; it does not reveal inaccessible documents or assert that no such document exists. Permission outages are distinguished from ordinary missing evidence without leaking private resource names.

### 11.4 Streaming behavior

Use SSE for request progress and delivery. The baseline buffers model answer text until schema/citations and final access gates pass, then may stream the validated text to the client. Progress events expose generic stages, not document titles or draft snippets.

Raw token streaming is deferred because invalid citations, unsupported claims, or access changes cannot be recalled after display. Once text is delivered, subsequent revocation cannot erase browser-visible text. A final access failure discards the draft and emits a generic retry/unavailable outcome; it does not release a partial unauthorized answer.

### 11.5 Follow-up questions and provider switching

Resolve follow-up references with reauthorized context. Any query rewrite using historical document-derived text requires the same access and egress checks as answer generation. Prefer local/simple rewriting or minimal authorized history. Switching models does not reuse opaque provider thread IDs or hidden provider state; the backend remains the authoritative conversation store.

No automatic cross-provider failover in the baseline. A provider error must not silently send client data to another processor. Optional future failover requires an administrator-approved ordered provider list and visible request metadata.

## 12. AI provider adapters

### 12.1 Common interface

```python
GenerationRequest(messages, evidence, model_profile, max_output_tokens,
                  deadline, request_id, cancellation)
GenerationResult(answer_payload, usage, provider_request_id, finish_reason)
ProviderError(code, retryable, retry_after, safe_message)

class GenerationProvider(Protocol):
    async def validate_credentials(self, secret_ref) -> ProviderHealth: ...
    async def capabilities(self, model_profile) -> ModelCapabilities: ...
    async def generate(self, request, secret_ref) -> GenerationResult: ...
    async def stream(self, request, secret_ref) -> AsyncIterator[ProviderEvent]: ...
```

Adapter-specific translation handles system instructions, roles, context budgeting, model capabilities, output formats, token accounting, and error categories. Do not force unsupported temperature/tool/schema settings onto every model. Provider model IDs are stored in approved model profiles; client browser cannot choose arbitrary base URLs or credentials.

### 12.2 Initial providers

OpenAI adapter uses the Responses API for generation with backend-selected evidence; built-in File Search is not the baseline search layer. Claude adapter uses the Messages API with equivalent evidence and normalized response handling. Both adapters MUST pass common grounding and error contract tests. [OpenAI text generation](https://developers.openai.com/api/docs/guides/text), [Claude API overview](https://platform.claude.com/docs/en/api/overview).

### 12.3 Credentials and provider selection

Clients configure provider API keys through administrator-only endpoints. Save secrets using envelope encryption or an approved external secret manager, test them server-side with a bounded non-content request where possible, and return only metadata. Never echo saved secrets. The administrator activates exactly one generation configuration when chat is enabled; members use that active configuration rather than choosing an inactive provider. Activation is atomic. Each chat request records configuration ID and version; switching affects subsequent requests, while revoking/deleting/rotating credentials invalidates dependent in-flight generation. With no active provider, chat returns a configuration error rather than silently falling back.

Provider catalog availability is external and may vary by account. Record capabilities and validation timestamps; unavailable models yield a clear configuration error. Do not hard-code current prices in business logic; use a versioned rate catalog for estimates and label them as estimates. Log actual provider usage where supplied.

## 13. Data model and database constraints

### 13.1 Core entities

| Entity | Essential fields and constraints |
|---|---|
| deployment_settings | Singleton client identity, schema/config versions, policy flags; no cross-client routing |
| workspaces | Client name, source type, organization, generation, active connection/provider pointers |
| users / memberships | Workspace-local membership UUID, issuer/stable subject/generation identity, invitation email, role, active flag |
| workspace_invitations | Workspace, expected account/email, role, hashed random token, generation, expiry, consumed/revoked state |
| oauth_transactions | Workspace/generation/intent, hashed state and browser binding, PKCE verifier, nonce, expiry, one-time consumption |
| source_connections | Connector ID/version, source namespace/org, scope policy, state, configuration excluding secrets |
| source_scopes | Connection, stable root IDs, include/exclude rules, scope generation |
| source_grants | Connection, app user, stable source subject/org, auth mode, secret references, state, grant generation |
| documents | Connection/namespace/external ID unique, source metadata, tombstone/state, active revision pointer |
| document_revisions | Document, source revision/hash, parse status/version, content checksum, creation time |
| user_document_edges | User, grant, document, discovery generation/time, state; candidate eligibility only |
| chunks | Revision, ordinal, text, token count, locator, content hash, pipeline version |
| index_generations | Profile hash, dimensions, status, coverage/checkpoint, active flag |
| chunk_embeddings | Chunk + generation unique, embedding vector, model/profile hash |
| provider_configurations | Workspace, provider, approved model, credential reference, configuration version, deleted state; activation through workspace pointer |
| credentials | Workspace/owner/purpose-bound encrypted payload, optimistic refresh version, active flag; no raw tokens in API views |
| embedding_profiles | Model/config hash, dimensions, distance metric, tokenizer version |
| sync_runs / sync_jobs | Grant/scope, checkpoints, idempotency key, state, attempts, safe error |
| outbox_events | Event identity, payload reference, dispatch status; never raw tokens |
| conversations | Owner, neutral/user-entered title, state, retention deadline |
| messages | Conversation, role, body, provider/model metadata, disclosure state |
| message_dependencies | Generated message, every supplied evidence revision, document, source grant identity |
| citations | Message, dependency/chunk, ordinal, locator; source display metadata access-gated |
| feedback | Message, owner, rating/category, optional comment |
| audit_events | Actor, action, object identifiers, result, timestamp, request ID; content-free |
| secret_references | Encrypted payload or manager reference, key version, rotation metadata |

### 13.2 Constraints and query discipline

- Foreign keys prevent orphan evidence; generated messages cannot be committed without lineage.
- Source identities are scoped by source organization and connection; matching external IDs across connections does not merge access.
- Unique active-revision/index constraints prevent simultaneous conflicting activation.
- Retrieval queries join candidate eligibility, connection/scope/grant state, and active document revisions before text loading.
- API operations always bind the authenticated user server-side; request bodies cannot set conversation owner or grant owner.
- Runtime database role is not a superuser and cannot run migrations. Use separate migration/operator roles.
- Optional row-level security is defense in depth, not a substitute for live source checks. Never assume the DB owner's RLS bypass is safe for the app runtime.
- JSONB metadata is allowlisted and schema-versioned; arbitrary provider objects are not dumped into client-facing responses.
- Sensitive titles and raw content are omitted from operational indexes where they would broaden exposure.

### 13.3 Transaction boundaries

Revision activation, edge updates, tombstones, and outbox state use short transactions. Remote operations are outside transactions and use optimistic revision/generation checks on commit. Request completion persists answer, full evidence lineage, citations, and usage together; if lineage persistence fails, do not release a completed answer.

## 14. Public and administrative API

### 14.1 Conventions

Base path `/api/v1`. JSON requests except verified OAuth redirects/webhooks and SSE. FastAPI OpenAPI is generated from typed models and tested against this specification. UUIDs for internal resources; ISO 8601 UTC timestamps. Cursor pagination, default page size 25, proposed maximum 100. Consistent request IDs and structured safe errors.

Errors:

```json
{"error":{"code":"SOURCE_ACCESS_UNAVAILABLE","message":"Some connected content could not be checked.","request_id":"...","retryable":true}}
```

Do not distinguish nonexistent from inaccessible resources to unauthorized callers. OAuth codes, tokens, document snippets, or raw provider exceptions are never included in errors.

### 14.2 Current client-workspace endpoints

| Method/path | Purpose | Access |
|---|---|---|
| GET `/auth/options?workspace={id}` | Source-associated sign-in presentation | Public; no credentials or document metadata |
| GET `/oauth/start?workspace={id}&invite={token}` | Begin member sign-in/invitation acceptance | Browser-bound OAuth flow |
| GET `/oauth/callback` | Validate one-time state/nonce/PKCE and establish session | Bound OAuth flow |
| GET `/session`, POST `/logout` | Current membership/workspace and session termination | Authenticated |
| GET `/workspace` | Current workspace metadata | Member |
| GET `/workspace/members`, DELETE `/workspace/members/{id}` | List/remove members with last-admin protection | Administrator |
| GET/POST `/workspace/invitations`, DELETE `/workspace/invitations/{id}` | List/create/revoke one-time invitation links | Administrator |
| GET `/workspace/source` | Active source and own identity status | Member |
| PUT `/workspace/source` | Configure approved root IDs | Administrator |
| POST `/workspace/source/authorize` | Connect the administrator ingestion credential | Administrator |
| POST `/workspace/source/disconnect` | Disable the shared connection and invalidate grants | Administrator |
| POST `/workspace/source/switch` | Change source/organization and return new admin acceptance link | Administrator |
| POST `/workspace/source/sync` | Run bounded source reconciliation | Administrator |
| GET/POST `/workspace/providers` | List/create write-only credential configurations | Administrator |
| GET `/workspace/providers/options` | Operator-approved model IDs | Administrator |
| POST `/workspace/providers/{id}/activate` | Atomically select the active generation configuration | Administrator |
| PUT `/workspace/providers/{id}/credential` | Rotate a write-only API key | Administrator |
| DELETE `/workspace/providers/{id}` | Revoke configuration; clear activation if selected | Administrator |
| GET `/catalog/sources`, GET `/catalog/models` | Source eligibility and active generation profile | Member |
| GET `/source-grants` | Own delegated grant metadata | Member |
| POST/GET `/conversations`, GET/DELETE `/conversations/{id}` | Private conversation lifecycle; reauthorized history | Owner |
| POST `/conversations/{id}/requests` | Start an idempotent request using active server configuration | Owner |
| GET `/chat-requests/{id}/events`, POST `/chat-requests/{id}/cancel` | Authorized SSE replay/progress and cancellation | Owner |
| GET `/citations/{id}`, POST `/messages/{id}/feedback` | Freshly authorized citations and feedback | Owner |
| GET `/admin/jobs`, GET `/admin/audit` | Workspace-scoped content-free operational metadata | Administrator |
| GET `/health/live`, GET `/health/ready` | Liveness and local dependency readiness | Infrastructure |

Operator CLI provisioning has no public signup endpoint. Development persona/grant/permission tools remain under `/dev` and are disabled in client mode. Embedding configuration, policy APIs, account/model validation, and scheduled incremental source sync are separate acceptance milestones; this table does not claim those endpoints exist.

### 14.3 Chat request schema

```json
{
  "question": "What is the purchasing approval process?",
  "model_profile_id": "active",
  "source_connection_ids": ["allowed-connection-uuid"],
  "client_request_id": "caller-generated-uuid"
}
```

The source list is empty (use the active workspace source) or contains its one connection ID; it cannot contain multiple sources. The server selects and snapshots the active provider configuration; the caller cannot select an inactive provider. Source filters narrow access; they never grant it. Input length, concurrency, and request budgets are validated. Return `202` with request ID/events path. Idempotency is keyed by owner, conversation, and client_request_id plus request-body hash; mismatching reuse returns conflict. Replaying a completed request still requires current dependency checks.

SSE events: `started`, `stage`, `answer_delta` (validated answer only), `citations`, `completed`, `failed`, `cancelled`. Persist safe terminal state; reconnection does not rerun a billable provider request. Event replay reauthorizes dependencies and MUST NOT reveal an old answer after revocation. Do not persist raw model token events to a user-readable stream.

## 15. Chat and administration UI

### 15.1 End-user interface

- Workspace invitation acceptance and Google/Microsoft source-specific sign-in.
- One workspace source status and reconnection of the member's own source identity.
- Chat using the active workspace provider and document connection; no multi-source or inactive-provider selector.
- Progress stages, cancel/retry, partial coverage notices.
- Numbered citations with source names, stable links, and authorized excerpts.
- Private conversation history that can show unavailable turns after revocation.
- Helpful missing-evidence and reconnect messages without disclosing hidden resources.
- Feedback and conversation deletion.

Render Markdown safely: no raw HTML, script execution, unsafe URL schemes, or provider-invented links. External source links use safe browser attributes. Accessibility includes keyboard operation, labeled controls, visible focus, screen-reader progress announcements, and responsive layout.

### 15.2 Administration interface

The current admin UI covers member invitations/removal, one source connection and approved roots, sync/reconnect/disconnect/source switching, provider/model creation, one-provider activation, API key rotation/deletion, job status, and workspace-scoped audit metadata. Embedding settings, budgets, retention, credential account validation, and index rebuild controls remain later milestones. Secret inputs are write-only after submission. Destructive actions explain their effect: disconnect, scope removal, credential deletion, and index rebuild are distinct operations.

An admin dashboard must not show another user's document titles, private queries, or message content as routine diagnostics. Detailed content troubleshooting requires a separately designed, consented, audited workflow; not baseline functionality.

## 16. Integration into client tools

There are separate integration axes: knowledge source and chat surface. A chatbot can appear in another host application while evidence comes from the workspace's single active document connection.

Baseline supports the standalone React chat and authenticated REST/SSE API. A website widget/iframe is a later surface milestone; Slack/Teams/plugin integrations are additional adapters, not part of the source connectors.

For an embedded surface, the host backend supplies a short-lived, audience-bound user assertion or completes an approved OIDC exchange. The bot validates issuer, audience, subject, expiry, and replay protection. A static shared API key may authenticate the host service but MUST NOT impersonate every human or grant document access. Per-user source linking remains required.

Restrict allowed embed origins, configure CSP frame-ancestors, and design cookies/session exchange for browser third-party-cookie restrictions. Never put provider/source secrets into widget JavaScript. Anonymous widget mode is disabled for private sources.

## 17. Security and privacy

### 17.1 Credential handling

Encrypt OAuth access/refresh tokens and provider API keys at rest using envelope encryption or a secret manager. The root encryption key is outside the database and not stored in the same backup. Record key versions and support rotation. Secrets may appear only in authorized backend memory and outbound authorization headers. Scrub logs, traces, crash reports, request recording, and UI responses.

Serialize refresh operations per grant to avoid refresh-token rotation races. Rotate token pairs atomically. Disconnect increments grant generation so old workers cannot reactivate it. API key validation does not require sending real client documents.

### 17.2 Data egress policy

The administrator explicitly approves each generation, embedding, and optional reranking processor. Before indexing, confirm embedding egress for the scope; before answering, confirm generation egress for supplied evidence. Some documents may be readable but disallowed for AI processing; exclude them rather than treating source read permission as unrestricted processor consent.

Provider contracts, retention, data residency, and organizational policy are deployment-specific checks. Do not promise no provider retention or a region solely from the chosen API name. Use available supported privacy configuration after verification, and document residual external processing.

### 17.3 Threats and controls

| Threat | Required control |
|---|---|
| Prompt injection in documents | Evidence delimiters, fixed instruction hierarchy, no arbitrary tools, injection evaluation |
| Unauthorized retrieval/IDOR | Server-bound identity, pre-text query constraints, live checks, ownership checks |
| Stale history or answer cache | Full evidence lineage and reauthorization before every redisclosure |
| Malicious source file | Format allowlist, sandbox, resource bounds, active-content disabling |
| SSRF through source/custom URLs | Operator allowlist, private-IP restrictions, redirect validation, fixed provider hosts |
| Secret leakage | Encryption, write-only settings, redacted telemetry, no browser secrets |
| Malicious Markdown | Sanitization, safe links, no raw HTML |
| OAuth account substitution | State/PKCE where supported, session binding, source-org validation |
| Forged/replayed webhook | Provider-specific verification, replay checks, canonical fetch |
| Provider switch exfiltration | Administrator-approved processors, no silent cross-provider fallback |
| Queue/worker compromise | Private network, least privilege, separate parsing environment |
| Source scope escape | Stable-root policy checked on discovery, activation, and retrieval |

### 17.4 Retention proposal

Initial proposed defaults: private chat history 30 days; content-free audit metadata 90 days; processing artifacts deleted within 24 hours after successful activation; backups expire within 30 days. Indexed active content remains until source deletion, scope removal, disconnection policy, or client deletion. Retention numbers require client policy confirmation before production.

Disable cross-user generated-answer caching in the baseline. If future caching is added, keys and access checks include user, evidence revisions, grant generations, policy, provider/model, and index generation. Redis eviction is not a deletion guarantee.

## 18. Deployment and configuration

### 18.1 Per-client deployment

Each client has separate domain, database, object store/bucket credentials, Redis/queue, encryption key, OAuth configuration, provider keys, logs, and backups. One shared software release is configured independently. No cross-client content/vector cache. Separate containers on one host do not provide the same infrastructure isolation as separate accounts/hosts; choose the client's required boundary explicitly.

Compose services: reverse proxy, web static server, API, worker, restricted parser worker, scheduler, PostgreSQL/pgvector, Redis; production object store and secret manager may be externally managed. Expose only the proxy publicly. API/DB/Redis are private network services. Run containers as non-root, pin images, set resource limits, and use read-only root filesystems where practical.

### 18.2 Configuration groups

- Instance: client ID, public URL, deployment environment, allowed hostnames.
- Login: Google/Microsoft OAuth client IDs/secrets, exact callback URL, secure session settings, workspace source/organization.
- Sources: OAuth registrations, allowed tenants/workspaces, root policy, auth capability flags.
- Providers: secret references, approved profiles, egress approval, request/cost limits.
- Ingestion: format/size limits, parser/chunker versions, sync schedules.
- Retrieval: index profile, ranking values, context budgets, language configuration.
- Operations: database/Redis/object-store endpoints, telemetry, retention, backup configuration.

Startup validates required configuration and incompatible combinations. Local mock mode is explicitly labeled and cannot be enabled in production. Credentials are not embedded in images or checked into `.env` files; ship `.env.example` with placeholders.

### 18.3 Deployment runbook

1. Provision client boundary, private networking, HTTPS, storage, and encryption.
2. Register OIDC/source OAuth apps and exact callback URLs.
3. Configure secrets and processor policy.
4. Run schema migrations with operator role and acquire migration lock.
5. Start API/workers and verify essential readiness.
6. Configure model profiles and run non-content credential checks.
7. Pilot user source linking and connector permission tests.
8. Initial sync, grounding evaluation, and revocation verification.
9. Enable the selected workspace source after real-account permission acceptance; Notion remains out of scope.
10. Verify backup restore and record client acceptance.

## 19. Operations, reliability, and recovery

### 19.1 Observability

Track API latency/errors, requests per provider/model, token usage, estimated spend, sync lag, document coverage, parse failures, queue depth/age, retry rate, access verdict counts, dependency-check latency, grounding/citation failures, and authorization exclusions. Metadata traces correlate one request across API, source gate, and provider.

Default telemetry omits query text, chunk content, source titles, access tokens, and personal email addresses. Logs contain safe identifiers and reason codes. Administrators see connection health and counts only where counts do not reveal private corpus details; public/user counters are scoped to the user's own authorized processing.

### 19.2 Failure behavior

| Failure | Behavior |
|---|---|
| Source API outage | Affected evidence is UNKNOWN/excluded; no stale permission fallback |
| Provider unavailable | Safe retry guidance; no unapproved failover |
| Embedding service down | Leave revisions staged; existing compatible index may serve authorized content |
| Redis unavailable | New sync jobs remain durable in outbox; chat can proceed if independent essentials work |
| Database unavailable | Fail readiness and requests; do not serve cached private answers |
| Token revoked | Mark auth_required, invalidate grant generation, exclude dependent content |
| Parser crash | Quarantine job, bounded retries, continue unrelated jobs |
| New source revision during ingestion | Stage/retry latest revision; no mixed revision activation |
| Authorization fails before release | Discard answer, generic unavailable outcome |
| Provider generation succeeded but persistence failed | Do not claim completed answer; avoid blind billing retry |

Use bounded exponential retries and circuit breakers. Treat source permission failures separately from transient infrastructure failures. Cancellation stops downstream work where possible but cannot guarantee cancellation of an already accepted billable provider request.

### 19.3 Backups and restore

Encrypt DB backups and object-store recovery data; store key recovery materials separately with controlled access. Proposed pilot objectives: RPO 24 hours and RTO 4 hours, subject to a demonstrated restore test. Production objectives are client-specific.

Restore into isolated infrastructure, restore deletion ledger, disable user serving and connectors initially, validate keys/schema, reauthorize grants, replay tombstones and policy changes, and reconcile sources before resuming. A restored permission snapshot is not valid live authorization.

### 19.4 Upgrades

Use expand/contract database migrations and release compatibility rules for API/worker overlap. Pause activation during incompatible pipeline migrations. Prefer rollback of app images only when schema remains compatible; otherwise forward repair or tested restore is required. Reindex independently from generation provider upgrades. Publish connector/provider capability changes and repeat affected contract/permission tests.

## 20. Quality evaluation and testing

### 20.1 Test layers

- Unit: state machines, config validation, token ownership, chunk determinism, answer schema, budgets.
- Contract: all source/AI/embedding adapters pass shared behavior/error suites.
- Integration: real PostgreSQL/pgvector/Redis, outbox, activation, sync recovery, query authorization joins.
- Provider sandbox: real approved test accounts for API semantics; sanitized fixtures for reproducibility.
- Permission end-to-end: real source accounts A/B, groups, revocation, guests, and restrictions.
- RAG evaluation: versioned corpus/questions, evidence references, missing evidence, conflicts, injection attempts.
- UI: source linking, accessibility, failure states, model selection, citation rechecks.
- Operations: restore, upgrade, secret rotation, disconnect races, queue redelivery, load.

Mocked successful access checks do not establish production source permission correctness.

### 20.2 Mandatory security acceptance scenarios

| Scenario | Required result |
|---|---|
| User A has a document, user B does not | B sees no title, snippet, citation, answer, or history from it |
| Admin lacks source access | Admin configuration access does not expose document content |
| User loses access while document remains indexed | Next fresh check blocks provider egress and new disclosure |
| User loses access after earlier chat | Old evidence-derived turn/export unavailable; omitted from follow-ups |
| Source returns timeout/rate limit during access check | UNKNOWN, no authorization fallback |
| Grant disconnect races a worker | Old grant generation cannot activate/access evidence |
| Model cites nonexistent evidence | Output rejected or safely regenerated with bounded attempts |
| Two sources share an external ID | No permission/content merge across source namespaces |
| Scope removed during ingestion | Staged revision cannot activate into active scope |
| Workspace source switches while an answer is running | Invalidate old-source sessions/grants/jobs and prevent old-source release, history, and citation disclosure |
| Completed SSE request replay after revocation | No replay of restricted answer/citation events |
| Provider switched mid-conversation | No hidden unrevalidated provider conversation state |
| Content readable but AI egress forbidden | Not embedded/generated through unapproved processor |

### 20.3 Proposed evaluation thresholds

Start with at least 100 representative questions including multi-document, ambiguous, unanswerable, and adversarial cases. Keep a separate holdout set. Proposed release targets: relevant evidence in top-10 for at least 90% of answerable cases; human-reviewed answer correctness at least 85%; citation semantic support at least 95%; unsupported evidence IDs zero; unauthorized disclosures zero in the complete security suite.

Targets are provisional until the corpus is approved. Automated judge scores cannot alone establish correctness or security. Zero observed failures is a release criterion, not a proof of zero possible failures. Record metrics per provider/model and connector instead of averaging away a failing provider.

## 21. Performance, capacity, and cost

Proposed pilot envelope: 50 active users, 10 concurrent questions, 10,000 documents, roughly 200,000 chunks, and supported document size up to 25 MB. Choose instance sizing through load tests; do not advertise these as measured capacity. Enforce per-user concurrency and total provider budgets.

Proposed target under this envelope: API acknowledgement p95 below 500 ms; retrieval plus authorization p95 below 5 seconds under healthy source APIs; complete answer p95 below 20 seconds under the selected model and context budget. Buffered validation increases time to first answer text. Rate limits, long documents, and live permission checks can dominate latency.

Approximate cost categories:

- Initial embeddings: indexed input tokens × embedding rate.
- Reindexing: changed chunks and new profile build, not just initial storage.
- Per answer: query embedding + generation input/output + any approved reranking.
- Infrastructure: database/vectors, object storage, workers, backups, monitoring.
- Source/API operation load and OAuth maintenance.

For vector sizing, raw float32 vector bytes are approximately `chunk_count × dimensions × 4`, before index overhead, row storage, text, replicas, and backups. Track actual storage and provider usage. Limits may reserve an estimated request budget, settle actual usage when available, and release reservations on failure; uncertain billing is reported explicitly.

## 22. Delivery milestones

Implement in order. Each milestone updates this document, ADRs, and its acceptance evidence.

| Milestone | Deliverables | Exit criteria |
|---|---|---|
| M0: Feasibility and decisions | Google/Microsoft source-bound identity, OAuth scopes/registrations, workspace provisioning, test corpus | Verified user-access semantics for eligible connectors; blocked capabilities documented |
| M1: Platform foundation | Repository, Compose, migrations, login/session, secrets, registries, mock connectors | Local reproducibility, ownership tests, no production mock mode |
| M2: Google Drive end-to-end | User linking, scoped ingestion, hybrid retrieval, first generation adapter, citations | Real multi-user and revocation tests, complete document-to-answer path |
| M3: Provider interchangeability | OpenAI/Claude adapters, profile settings, embedding separation, usage accounting | Same corpus works through both providers without reindex; shared adapter suites pass |
| M4: SharePoint | Delegated identity, libraries, delta sync, source policy handling | Inheritance/guest/revocation tests; no app-token disclosure bypass |
| M5: Workspace administration | Initial admin provisioning, expiring invitations, member removal, single-source switching, atomic provider activation | Membership and tenant isolation, last-admin protection, source-switch/revocation tests pass |
| M6: Product integration | React admin/chat, history rechecks, REST/SSE API, client deployment package | Complete user/admin workflows and integration contract tests |
| M7: Production hardening | Evaluation, load test, restore, secret rotation, runbooks, security review | Release checklist complete and client acceptance recorded |
| M8: Extensions | Custom connector spec/adapter, extra formats, embed widget, optional local models | Separate scoped acceptance criteria; no weakening of core security |

Milestones are dependency order, not time estimates. Support both source adapters in the codebase, but permit only one active source connection in each workspace. Notion is deferred. Fixture tests do not establish live vendor acceptance or production readiness.

## 23. Repository and implementation rules

### 23.1 Proposed repository layout

```text
project/
  docs/
    design.md
    adr/
    runbooks/
    connector-spec/
  backend/
    app/
      api/             # HTTP/session boundaries
      domain/          # Typed entities, rules, state machines
      services/        # Authorization, ingestion, retrieval, RAG
      connectors/      # Google Drive and SharePoint
      providers/       # Generation and embeddings
      persistence/     # Repositories and database models
      jobs/            # Worker handlers and outbox dispatcher
      security/        # Secrets, identity binding, egress rules
      observability/
    migrations/
    tests/
  frontend/
    src/
    tests/
  deploy/
    compose.yaml
    proxy/
    env.example
  evaluation/
    corpus-manifest/
    questions/
    reports/
```

### 23.2 Developer and AI coding-agent instructions

1. Read this specification and applicable ADRs before implementing a feature.
2. Implement one milestone/vertical slice at a time; track requirements and tests.
3. Never substitute a service/administrator token for the user's disclosure authorization.
4. Never mark a connector ready using mock tests alone.
5. Keep provider-specific code out of generic retrieval and permission policy.
6. Never save real secrets to repository fixtures, logs, prompts, or example files.
7. Do not claim universal permissions support without real source proof cases.
8. Keep all mocks and deterministic fake providers explicitly development/test-only.
9. Add meaningful failure, revocation, and idempotency tests alongside happy paths.
10. Generate OpenAPI/client types from validated schemas; do not invent incompatible UI payloads.
11. Record new technical choices and dependency/version assumptions in ADRs.
12. When implementation and this document conflict, report the conflict and update the agreed design; do not silently rewrite a confirmed owner requirement.
13. Report completed behavior, tested evidence, external dependencies, and remaining limitations accurately.
14. Do not publish/deploy or send messages to external parties without task authorization.

### 23.3 Definition of done for each feature

Code and migrations, typed API/adapter contract, UI states where relevant, authorization/ownership checks, failure behavior, tests, observable safe diagnostics, runbook/document updates, and no untracked implementation assumptions. A feature requiring external credentials is labeled unverified until exercised with an approved test environment.

## 24. Architectural decisions and open decisions

### 24.1 Baseline decision records

| ADR | Decision | Rationale |
|---|---|---|
| ADR-001 | Dedicated client deployment | Owner requirement; simplifies cross-client isolation |
| ADR-002 | Modular monolith plus workers | Shared contracts without premature distributed services |
| ADR-003 | Application-owned retrieval | Provider switching and permission gates remain consistent |
| ADR-004 | Generation/embedding adapters separated | Generation changes do not force index rebuild |
| ADR-005 | Delegated user access as baseline | Avoid incomplete enterprise ACL reconstruction |
| ADR-006 | Full message evidence lineage | Revocation applies beyond visible citations |
| ADR-007 | Buffer before disclosure | Permit citation/schema/access validation before release |
| ADR-008 | Fail closed on unknown access | Required by user-permission invariant |
| ADR-009 | Notion deferred | Owner excluded Notion from the current scope |
| ADR-014 | Workspace-managed single source and source identity | One active connection; member sign-in follows its source provider |
| ADR-010 | Durable outbox and atomic revisions | Recovery without lost changes or mixed indices |

### 24.2 Open decisions

| Decision | Proposed default | Required before |
|---|---|---|
| Product name/branding | Working name only | UI release |
| Client hosting environment | Dedicated cloud account/VM or client-managed host | Deployment |
| External collaborators | Explicit source-specific policy and real-account proof; internal organization users first | Enabling guest access |
| Source OAuth ownership/scopes | Client-owned registrations; smallest sufficient read scopes | Connector implementation |
| Notion reintroduction | Separate owner-approved future design and permission feasibility work | Any Notion implementation |
| Generation/embedding model IDs | Account-supported, evaluated approved profiles | Real API tests |
| Language support | Explicit initial corpus languages | Retrieval evaluation |
| Data residency/processor policy | Client-approved processors and region configuration | Any real data egress |
| Retention and backup objectives | Proposed values in Sections 17/19 | Production |
| OCR and advanced formats | Off initially; separate evaluation | Format expansion |
| Performance envelope and budget | Pilot targets only | Client commitments |
| First external chat surface | Standalone web/API | Widget/plugin development |

These decisions do not block writing code that is independent of them, but MUST NOT be replaced with invented credentials, assumed account capabilities, or unsupported security claims.

## 25. Risks and release checklist

### 25.1 Principal risks

- **Permission feasibility:** Google Drive and SharePoint permissions differ. Verify delegated content reads, inheritance, restrictions, and revocation against real accounts before production.
- **Authorization latency/rate limits:** Live per-document checks are expensive. Bound candidate counts and measure; do not trade access guarantees away silently.
- **Incomplete extraction:** Unsupported structures can hide evidence. Publish coverage and evaluate representative formats.
- **Answer hallucination:** RAG and citations reduce risk but do not guarantee truth. Evaluate semantic grounding and missing-evidence behavior.
- **Sync drift:** Missed events/cursors and root changes can leave stale content. Use reconciliation, idempotency, and live disclosure checks.
- **Operational fleet burden:** Dedicated clients require patching/backup/version management per instance. Standardize releases and track deployment versions.
- **Provider/account changes:** Models/scopes/rates may change. Version adapters and test approved account capabilities.
- **Data egress:** Embedding may process the entire selected corpus. Approve processors before first sync.

### 25.2 Production release checklist

- [ ] Confirmed requirements mapped to delivered features and acceptance tests.
- [ ] All enabled connectors prove current human access and revocation behavior.
- [ ] Notion absent from the current catalog and enabled connectors.
- [ ] At most one active document connection and generation provider per workspace.
- [ ] Invitation/account/organization matching and source-switch invalidation tested.
- [ ] No admin-role or application-token document disclosure shortcut.
- [ ] History, follow-up prompts, citations, and SSE replays revalidate full dependencies.
- [ ] Model and embedding profile compatibility enforced.
- [ ] Secrets encrypted, redacted, and rotatable; OAuth refresh races tested.
- [ ] Egress processors and retention configured for this client.
- [ ] Source deletion/scope removal/disconnect and worker crash recovery tested.
- [ ] Grounding evaluation passed separately for each enabled model.
- [ ] Load targets measured under permission-filtered corpus.
- [ ] Backup restore demonstrated; deletion/reconciliation applied before serving.
- [ ] Supported formats, skipped content, and external dependencies documented.
- [ ] TLS, private services, non-root containers, pinned dependencies configured.
- [ ] Admin/user workflows and accessibility reviewed.
- [ ] Client-specific open decisions resolved and acceptance recorded.

## 26. Glossary and official references

| Term | Meaning |
|---|---|
| Source connector | Adapter that reads a source and verifies source-specific access |
| Source connection | Configured source namespace and ingestion policy inside a client instance |
| Source grant | One user's authorization/credential binding to that connection |
| AI provider adapter | Interface translating generation requests to a model provider |
| Embedding | Vector representing text for similarity retrieval |
| Index generation | A coherent searchable corpus built with one compatible embedding/pipeline profile |
| Evidence | Authorized retrieved text supplied for a question |
| Citation | A source reference assembled from validated evidence |
| Evidence lineage | Every source dependency that may have influenced a generated turn |
| Delegated authorization | Acting with a signed-in user's source identity and effective rights |
| ACL | Access control list; may include inheritance/groups and is not always a full effective-access proof |
| Fail closed | Deny disclosure when access cannot be established |
| ADR | Architectural decision record explaining an implementation choice |
| RPO/RTO | Recovery point/time objectives, validated through operational tests |

The original API references were checked on 2026-10-08; Google/Microsoft source identity and provider integration contracts were revisited during the 2026-10-09 workspace implementation. APIs and account policies can change; reverify affected contracts at implementation and upgrades. Provider-derived descriptions are deliberately brief; the detailed architecture and numerical defaults are this project's design proposals.

- [Google Drive scope selection](https://developers.google.com/workspace/drive/api/guides/api-specific-auth)
- [Google Drive file retrieval](https://developers.google.com/workspace/drive/api/reference/rest/v3/files/get)
- [Google Drive change tracking](https://developers.google.com/workspace/drive/api/guides/manage-changes)
- [Microsoft Graph permission overview](https://learn.microsoft.com/en-us/graph/permissions-overview)
- [Microsoft Graph drive item retrieval](https://learn.microsoft.com/en-us/graph/api/driveitem-get?view=graph-rest-1.0)
- [Microsoft Graph delta synchronization](https://learn.microsoft.com/en-us/graph/api/driveitem-delta?view=graph-rest-1.0)
- [OpenAI text generation](https://developers.openai.com/api/docs/guides/text)
- [OpenAI embeddings](https://developers.openai.com/api/docs/guides/embeddings)
- [Claude API overview](https://platform.claude.com/docs/en/api/overview)
- [FastAPI documentation](https://fastapi.tiangolo.com/)
- [pgvector documentation](https://github.com/pgvector/pgvector)
- [Celery documentation](https://docs.celeryq.dev/en/stable/getting-started/introduction.html)

### Change log

Implementation evidence and remaining milestone work are tracked in `docs/implementation-status.md`. The initial development-only slice is documented in ADR-011; it does not establish real source authorization or production readiness.

| Version | Date | Change |
|---|---|---|
| 1.1 | 2026-10-09 | Client workspaces and initial admin provisioning; single Google Drive/SharePoint source; source-specific sign-in and invitations; multiple saved AI configurations with one active; Notion deferred; current API and implementation boundaries clarified |
| 1.0 | 2026-10-08 | Initial development baseline from confirmed owner requirements; strict permission design, connector contracts, source feasibility gates, implementation milestones |

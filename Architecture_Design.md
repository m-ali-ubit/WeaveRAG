# Connector RAG Platform — Architecture Diagrams

Baseline: [Technical design](RAG_Connector_Platform_Design.md), version 1.0. LightRAG is a proposed optional extension, not an approved baseline dependency. Notion answering remains gated until current end-user access can be verified. Arrows express logical dependencies or data flows, not public network exposure.

## 1. Complete component architecture

```mermaid
flowchart TB
    subgraph CLIENT["Client users and integration surfaces"]
        USER["End user"]
        ADMIN["Client administrator"]
        HOST["Client application backend"]
        CHAT["React chat interface"]
        SETTINGS["React administration interface"]
        EMBED["Embedded widget or plugin<br/>Future surface adapter"]
        USER --> CHAT
        ADMIN --> SETTINGS
        USER --> EMBED
        EMBED --> HOST
    end

    IDP["Client OIDC identity provider"]
    PROXY["HTTPS reverse proxy<br/>TLS, allowed origins, request limits"]
    CHAT --> PROXY
    SETTINGS --> PROXY
    HOST -->|"Authenticated API / user assertion"| PROXY

    subgraph INSTANCE["Dedicated client deployment"]
        subgraph API["FastAPI application"]
            HTTP["REST API and SSE endpoints<br/>Typed validation, ownership, idempotency"]
            SESSION["Login and session service<br/>OIDC issuer + subject binding"]
            POLICY["Policy service<br/>Roles, source scopes, approved processors, budgets"]
            LINK["Source identity linking<br/>OAuth state, token lifecycle, organization validation"]
            AUTH["Authorization service<br/>Fresh per-user source read checks<br/>ALLOW / DENY / UNKNOWN"]
            RAG["RAG orchestrator<br/>Question, evidence, model selection, deadlines"]
            SEARCH["Hybrid retrieval service<br/>Permission-filtered candidates<br/>Keyword + vector rank fusion"]
            EVIDENCE["Evidence assembly<br/>Allowed chunks, locators, context budget"]
            ANSWER["Answer validation and disclosure gate<br/>Schema, citation IDs, fresh access recheck"]
            HISTORY["Conversation service<br/>Private ownership and full evidence lineage<br/>Recheck history, citations and replay"]
            CONFIG["Administration service<br/>Source / provider configuration, sync health"]
            REG["Trusted connector and provider registry<br/>Versioned contracts and capability flags"]
            SECRETS["Secret access service<br/>Encrypted token / API key references<br/>Serialized refresh and rotation"]
            AUDIT["Audit and usage service<br/>Content-free events, token usage, spend estimates"]
            HTTP --> SESSION
            SESSION --> POLICY
            HTTP --> LINK
            HTTP --> CONFIG
            HTTP --> HISTORY
            HTTP --> RAG
            RAG --> POLICY
            RAG --> SEARCH
            SEARCH --> AUTH
            SEARCH --> EVIDENCE
            EVIDENCE --> AUTH
            RAG --> EVIDENCE
            RAG --> ANSWER
            ANSWER --> AUTH
            ANSWER --> HISTORY
            LINK --> REG
            CONFIG --> REG
            LINK --> SECRETS
            RAG --> AUDIT
        end

        subgraph ADAPTERS["Adapter layer"]
            SRC["Source connector contract<br/>Discover, fetch, changes, effective read check"]
            DRIVE["Google Drive adapter<br/>Delegated OAuth, selected roots, change tokens"]
            SP["SharePoint Online adapter<br/>Delegated Entra identity, libraries, delta sync"]
            NOTION["Notion adapter<br/>Pages, blocks, data sources<br/>Production permission capability gate"]
            CUSTOM["Custom source API adapter<br/>Future versioned contract"]
            GEN["Generation provider contract<br/>Messages, capabilities, usage, normalized errors"]
            OPENAI["OpenAI generation adapter"]
            CLAUDE["Claude generation adapter"]
            EMB["Embedding provider contract<br/>Profile, dimensions, model compatibility"]
            EMBAD["Configured embedding adapter<br/>Independent of generation provider"]
            SRC --> DRIVE
            SRC --> SP
            SRC --> NOTION
            SRC -.-> CUSTOM
            GEN --> OPENAI
            GEN --> CLAUDE
            EMB --> EMBAD
        end

        subgraph INGEST["Background ingestion and synchronization"]
            SCHED["Scheduler<br/>Incremental polls and reconciliation"]
            OUTBOX["Transactional outbox dispatcher"]
            QUEUE["Celery + Redis<br/>Queue transport, leases, rate counters"]
            WORK["Ingestion worker<br/>Idempotency, pagination, durable checkpoints"]
            FETCH["Document fetch stage<br/>Scope and revision validation"]
            PARSE["Restricted parser worker<br/>Format allowlist, CPU / memory limits<br/>No outbound network"]
            CHUNK["Normalization and chunking<br/>Stable source locators and pipeline versions"]
            BUILD["Embedding and revision staging"]
            ACTIVATE["Atomic activation<br/>Complete revision + index generation"]
            CLEAN["Lifecycle cleanup<br/>Tombstones, scope removal, retention purge"]
            SCHED --> OUTBOX
            OUTBOX --> QUEUE
            QUEUE --> WORK
            WORK --> FETCH
            FETCH --> PARSE
            PARSE --> CHUNK
            CHUNK --> BUILD
            BUILD --> ACTIVATE
            WORK --> CLEAN
        end

        subgraph DATA["Private client data stores"]
            PG[("PostgreSQL<br/>Users, grants, scopes, document revisions<br/>Chunks, jobs, conversations, lineage, audit")]
            VECTOR[("pgvector + full-text indexes<br/>Versioned embedding profiles<br/>Active revisions only")]
            BLOB[("Private object storage<br/>Bounded processing artifacts")]
            KEY["External secret manager / encryption key<br/>Separate from database backups"]
            BACKUP[("Encrypted backups<br/>Deletion ledger and restore reconciliation")]
            PG --- VECTOR
            PG --> BACKUP
            BLOB --> BACKUP
        end

        subgraph OPTIONAL["Optional graph extension — disabled by default"]
            LG["LightRAG adapter<br/>Authorized-scope graph-assisted retrieval"]
            GPROV["Graph provenance guard<br/>Every fact and summary tied to source revisions<br/>No mixed unauthorized contributions"]
            GSTORE[("Graph / entity / relationship storage<br/>Request-local or verified isolated scope")]
            GEX["Graph extraction model adapter<br/>Approved processor and scoped evidence only"]
            LG --> GPROV
            GPROV --> GSTORE
            LG --> GEX
        end

        OBS["Observability<br/>Redacted logs, metrics, tracing<br/>Sync lag, access verdicts, queue health"]
    end

    subgraph EXTERNAL["External systems and approved processors"]
        GAPI["Google Drive APIs"]
        MAPI["Microsoft Graph APIs"]
        NAPI["Notion APIs"]
        CAPI["Client custom source API<br/>Future"]
        OAPI["OpenAI API"]
        AAPI["Anthropic API"]
        EAPI["Approved embedding endpoint"]
    end

    PROXY --> HTTP
    SESSION --> IDP
    AUTH --> SRC
    LINK --> SRC
    REG --> SRC
    REG --> GEN
    REG --> EMB
    SRC --> SECRETS
    GEN --> SECRETS
    EMB --> SECRETS
    SECRETS --> KEY
    SECRETS --> PG
    DRIVE --> GAPI
    SP --> MAPI
    NOTION --> NAPI
    CUSTOM -.-> CAPI
    RAG --> GEN
    OPENAI --> OAPI
    CLAUDE --> AAPI
    SEARCH --> EMB
    BUILD --> EMB
    EMBAD --> EAPI
    SEARCH --> VECTOR
    EVIDENCE --> PG
    HISTORY --> PG
    CONFIG --> PG
    LINK --> PG
    AUDIT --> PG
    CONFIG --> OUTBOX
    OUTBOX --> PG
    WORK --> PG
    FETCH --> SRC
    FETCH --> BLOB
    PARSE --> BLOB
    ACTIVATE --> PG
    ACTIVATE --> VECTOR
    CLEAN --> PG
    CLEAN --> BLOB
    SEARCH -.->|"Optional, scoped evidence only"| LG
    GPROV --> AUTH
    GEX --> GEN
    HTTP --> OBS
    WORK --> OBS
    AUTH --> OBS

    classDef optional fill:#fff4d6,stroke:#b7791f,stroke-dasharray:5 5;
    classDef security fill:#e8f4ff,stroke:#2463a0;
    classDef storage fill:#eaf7ea,stroke:#397a39;
    class LG,GPROV,GSTORE,GEX,CUSTOM,CAPI,EMBED optional;
    class SESSION,POLICY,LINK,AUTH,ANSWER,SECRETS,KEY security;
    class PG,VECTOR,BLOB,BACKUP storage;
```

A user's source credentials are used for disclosure checks. An ingestion credential, administrator role, selected folder, or graph workspace does not grant document access. DENY and UNKNOWN both exclude evidence. The embedding processor is configured separately from the answer provider.

## 2. Question, authorization, and answer flow

```mermaid
sequenceDiagram
    actor U as End user
    participant UI as Chat interface
    participant API as FastAPI
    participant P as Policy and session
    participant DB as PostgreSQL / pgvector
    participant AU as Authorization service
    participant S as Source connector / API
    participant E as Evidence assembly
    participant G as Generation adapter / provider
    participant V as Validation and disclosure
    participant H as History / lineage

    U->>UI: Ask question and choose approved model
    UI->>API: Create answer request with idempotency key
    API->>P: Check session, ownership, scopes, processor and budget
    P-->>API: Validated request or rejection
    API-->>UI: Request ID and safe progress events
    API->>H: Load only reauthorized follow-up context
    H->>AU: Check all source-derived history dependencies
    AU->>S: Fresh user-specific read checks
    S-->>AU: ALLOW / DENY / UNKNOWN
    H-->>API: Authorized context, omit unavailable turns
    API->>DB: Search candidate IDs within user edges and active scopes
    DB-->>API: Candidate IDs and local ranking metadata
    API->>AU: Verify candidate document read access
    AU->>S: Delegated effective content-access checks
    S-->>AU: Decisions
    AU-->>API: Allowed IDs only
    API->>DB: Load chunks for allowed documents
    DB-->>E: Authorized text and original source locators
    E->>E: Rank and assemble bounded evidence
    E->>AU: Final fresh checks before model egress
    AU->>S: Recheck all included source objects
    S-->>AU: Current decisions

    alt No sufficient accessible evidence
        API-->>UI: Insufficient evidence / access unavailable outcome
    end

    opt Evidence passes access and processor policy
        E->>G: Question and authorized evidence
        G-->>V: Buffered draft and usage
        V->>V: Validate schema and evidence references
        V->>AU: Fresh pre-release evidence checks
        AU->>S: Recheck included documents
        S-->>AU: Current decisions
    end

    alt Pre-release check fails (Any dependency denied or unverifiable)
        V-->>UI: Discard draft, safe unavailable outcome
    else Pre-release check passes
        V->>H: Atomically persist answer, citations and ALL supplied dependencies
        H->>DB: Commit answer and lineage
        DB-->>H: Commit confirmed
        V-->>UI: Validated answer and original-source citations
    end
```

Validation of citation IDs is not proof that every claim is correct. Grounding evaluation remains required. No distributed transaction can prevent a source permission changing between a source check and transmission. Already displayed content cannot be recalled.

## 3. Source onboarding and document ingestion

```mermaid
flowchart TB
    A["Administrator configures source application<br/>Allowed organization and root boundaries"] --> B["User signs in and links source identity"]
    B --> C["Validate identity binding and OAuth state<br/>Store encrypted token references"]
    C --> D{"Verified end-user authorization capability?"}
    D -->|"No / uncertain"| BLOCK["Disable production answering<br/>Record capability blocker"]
    D -->|"Yes"| SELECT["User selects readable roots within admin policy"]
    SELECT --> DISC["Discover documents with user grant<br/>Paginate and persist provisional user edges"]
    DISC --> JOB["Persist idempotent sync work and source checkpoint<br/>Transactional outbox"]
    JOB --> QUEUE["Dispatch to Celery / Redis"]
    QUEUE --> FETCH["Fetch supported content at known revision"]
    FETCH --> CHECK{"Format, size, scope and revision valid?"}
    CHECK -->|"No"| SKIP["Skip / quarantine / retry with safe reason"]
    CHECK -->|"Yes"| PARSE["Restricted extraction<br/>Preserve headings, pages and block IDs"]
    PARSE --> CHUNK["Normalize and chunk<br/>Record pipeline versions and hashes"]
    CHUNK --> EGRESS{"Embedding processor approved?"}
    EGRESS -->|"No"| HOLD["Do not transmit content<br/>Configuration action required"]
    EGRESS -->|"Yes"| EMB["Embed with configured profile<br/>Same profile required at query time"]
    EMB --> STAGE["Stage complete revision and vectors"]
    STAGE --> VALIDATE{"Grant generation, scope and revision still valid?"}
    VALIDATE -->|"No"| RETRY["Discard or restage<br/>Never activate stale work"]
    VALIDATE -->|"Yes"| ACTIVE["Atomically activate revision<br/>Make it eligible for authorized retrieval"]
    ACTIVE --> POLL["Incremental changes and periodic reconciliation"]
    POLL -->|"Content update"| JOB
    POLL -->|"Confirmed deletion / scope removal"| TOMB["Immediately mark non-queryable<br/>Then purge vectors and retained artifacts"]
    POLL -->|"One user's access revoked"| EDGE["Invalidate that user's edge / grant<br/>Do not globally delete another user's document"]
```

## 4. Permission checks across every disclosure surface

```mermaid
flowchart LR
    REQ["Authenticated user request"] --> OWNER["Server-bound identity and resource ownership"]
    OWNER --> SCOPE["Active grant, selected source scope<br/>Active document revision"]
    SCOPE --> LIVE["Fresh effective read check<br/>Using requesting user's source identity"]
    LIVE --> DEC{"Access verdict"}
    DEC -->|"ALLOW"| EGRESS["Check approved processor policy<br/>when transmitting to AI"]
    DEC -->|"DENY"| EXCLUDE["Exclude / hide content<br/>No titles, snippets or source existence leak"]
    DEC -->|"UNKNOWN"| EXCLUDE
    EGRESS --> SURFACE{"Disclosure surface"}
    SURFACE --> MODEL["Model input<br/>Generation, rewriting, reranking"]
    SURFACE --> CHAT["New answer and citations"]
    SURFACE --> HISTORY["Saved chat and follow-up context<br/>Recheck ALL evidence dependencies"]
    SURFACE --> PREVIEW["Document previews and excerpts"]
    SURFACE --> REPLAY["SSE replay, exports and future caches"]
    SURFACE --> GRAPH["Optional graph facts / summaries<br/>Authorized provenance only"]
```

Administrative roles grant configuration rights, not additional source-content rights. Unknown access caused by a timeout, expired grant, or unsupported source mechanism fails closed.

## 5. Optional LightRAG extension

```mermaid
flowchart TB
    Q["User question"] --> BASE["Baseline vector + keyword retrieval"]
    BASE --> AUTH["Fresh source checks<br/>Select authorized chunks and revisions"]
    AUTH --> MODE{"Graph enabled and permission model verified?"}
    MODE -->|"No"| E["Baseline evidence assembly"]
    MODE -->|"Yes"| INPUT["Request-authorized evidence<br/>or a demonstrably isolated authorized scope"]
    INPUT --> EXTRACT["LightRAG entity and relationship extraction<br/>Approved processor only"]
    EXTRACT --> PROV["Preserve contribution-level provenance<br/>Document + revision + chunk lineage"]
    PROV --> GRAPH["Scoped graph storage<br/>No shared mixed-permission summaries"]
    GRAPH --> RETRIEVE["Graph-assisted relationship retrieval"]
    RETRIEVE --> GATE["Check every contribution and current source access<br/>Reject contaminated or unverifiable summaries"]
    GATE --> E
    E --> GEN["Our selected OpenAI / Claude adapter"]
    GEN --> CITE["Answer citing original document evidence"]
    CHANGES["Deletion, revision change, access revocation"] --> INVALIDATE["Invalidate derived graph contributions and caches"]
    INVALIDATE --> GRAPH
    INVALIDATE --> GATE
```

A client-wide graph is not a user permission boundary. The initial safe experiment is scoped to already-authorized evidence; a persistent shared graph requires additional contribution-aware authorization engineering. Graph extraction may add AI calls and cost. This extension must demonstrate better retrieval on client questions before adoption.

## 6. Logical data relationships

```mermaid
erDiagram
    USER ||--o{ SOURCE_GRANT : links
    SOURCE_CONNECTION ||--o{ SOURCE_GRANT : contains
    SOURCE_CONNECTION ||--o{ SOURCE_SCOPE : bounds
    SOURCE_CONNECTION ||--o{ DOCUMENT : identifies
    SOURCE_GRANT ||--o{ USER_DOCUMENT_EDGE : discovers
    USER ||--o{ USER_DOCUMENT_EDGE : has
    DOCUMENT ||--o{ USER_DOCUMENT_EDGE : eligible_hint
    DOCUMENT ||--o{ DOCUMENT_REVISION : versions
    DOCUMENT_REVISION ||--o{ CHUNK : contains
    CHUNK ||--o{ CHUNK_EMBEDDING : embeds
    INDEX_GENERATION ||--o{ CHUNK_EMBEDDING : groups
    EMBEDDING_PROFILE ||--o{ INDEX_GENERATION : defines
    USER ||--o{ CONVERSATION : owns
    CONVERSATION ||--o{ MESSAGE : contains
    MESSAGE ||--o{ MESSAGE_DEPENDENCY : records_all_evidence
    DOCUMENT_REVISION ||--o{ MESSAGE_DEPENDENCY : supports
    SOURCE_GRANT ||--o{ MESSAGE_DEPENDENCY : authorized_via
    MESSAGE ||--o{ CITATION : displays
    MESSAGE_DEPENDENCY ||--o{ CITATION : references
    CHUNK ||--o{ CITATION : locates
    MESSAGE ||--o{ FEEDBACK : receives
    SOURCE_GRANT ||--o{ SYNC_JOB : schedules
    SYNC_JOB ||--o{ OUTBOX_EVENT : dispatches
    PROVIDER_CONFIG ||--o{ MODEL_PROFILE : approves
    MODEL_PROFILE ||--o{ MESSAGE : generated_with
    SECRET_REFERENCE ||--o{ SOURCE_GRANT : secures
    SECRET_REFERENCE ||--o{ PROVIDER_CONFIG : secures
    USER ||--o{ AUDIT_EVENT : acts
```

The diagram shows principal logical associations, not a complete SQL schema. A source grant's encrypted token pair can require multiple secret references. Deleting a grant must preserve safe historical lineage identifiers or invalidate the affected turns; it must not silently erase provenance while keeping answers visible. User-document edges are discovery hints, not enduring permission grants.

## 7. Dedicated deployment and operations

```mermaid
flowchart TB
    RELEASE["One maintained codebase<br/>Pinned release images and migration versions"] --> A
    RELEASE --> B

    subgraph A["Client A — isolated data plane"]
        AP["Public HTTPS proxy"] --> AW["React UI + FastAPI"]
        AW --> AJ["Private workers / scheduler / Redis"]
        AW --> AD[("Private PostgreSQL + pgvector")]
        AJ --> AD
        AJ --> AB[("Private artifact storage")]
        AK["Client A secret manager / key"] --> AW
        AK --> AJ
        AD --> AR[("Encrypted backups")]
        AB --> AR
        AW --> AO["Redacted client A telemetry"]
        AJ --> AO
    end

    subgraph B["Client B — isolated data plane"]
        BP["Public HTTPS proxy"] --> BW["React UI + FastAPI"]
        BW --> BJ["Private workers / scheduler / Redis"]
        BW --> BD[("Private PostgreSQL + pgvector")]
        BJ --> BD
        BJ --> BB[("Private artifact storage")]
        BK["Client B secret manager / key"] --> BW
        BK --> BJ
        BD --> BR[("Encrypted backups")]
        BB --> BR
        BW --> BO["Redacted client B telemetry"]
        BJ --> BO
    end

    AW --> AE["Client A linked source identities<br/>and approved AI credentials"]
    AJ --> AE
    BW --> BE["Client B linked source identities<br/>and approved AI credentials"]
    BJ --> BE
    AR --> RESTORE["Restore to isolated environment<br/>Apply deletion ledger, reauthorize and reconcile<br/>before enabling user serving"]
    BR --> RESTORE
```

No cross-client document, graph, vector, answer, credential, or conversation cache is shared. Dedicated deployments still require per-user authorization inside each client. Infrastructure operators are a privileged trust boundary, and encryption keys are recovered separately from content backups.

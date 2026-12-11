# ADR-014: Workspace-managed single source and source-associated identity

Date: 2026-10-09
Status: Accepted product direction; fixture implementation verified, live acceptance pending

The owner refined the product to client workspaces with an initial administrator, invited members, one active document source, and multiple saved AI provider configurations with one active. Google Drive uses Google member sign-in; SharePoint uses Microsoft. Notion is deferred.

Store each membership as a workspace-local user, preserving the existing user-owned RAG interfaces. Bind memberships by workspace/source generation/issuer/stable subject; never merge source accounts based solely on email. Google invitation matching uses verified organization/email; Microsoft matching uses the invited directory object ID, verified against the delegated profile.

Separate the admin ingestion credential from member read credentials. Ingestion edges are discovery hints, never permission grants. Keep fresh delegated content checks before generation, release, history, citations, and SSE replay, including all supplied evidence. Admin role does not bypass document access.

Use workspace pointers for the active source and generation configuration. Serialize admin mutations against the workspace row and revalidate current actor membership inside the transaction. A source switch invalidates old identities and pending work and creates its new-generation admin recovery invitation in the same transaction. Provider requests snapshot configuration/version; rotation and deletion revoke dependent in-flight configurations. No automatic provider fallback.

Initial live sync is manual bounded full reconciliation. Scheduled incremental feeds/worker integration and provider account readiness validation remain later acceptance work. Binary parsers run with resource limits in a separate credential-free process; this is not a full hostile-parser sandbox. Production remains gated until real-account and operational acceptance passes.

A future cross-workspace account experience requires a separate account abstraction. Work was performed in the existing feature checkout because the application was largely untracked and absent from HEAD; creating a clean Git worktree would have omitted it. Git author identity is unset, so the verified changes are not committed.

See [canonical design](../../WeaveRAG_Design.md), [workspace spec](../superpowers/specs/2026-10-09-client-workspace-design.md), [plan](../superpowers/plans/2026-10-09-client-workspace.md), and [verification](../verification.md).

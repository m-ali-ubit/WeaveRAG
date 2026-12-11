# Client workspace runbook

Use [README](../../README.md#configure-a-client-workspace) for the current provisioning commands and environment settings. [ADR-014](../adr/014-client-workspaces.md) records scope and identity decisions.

## Provision and connect

1. Migrate the database and configure a persistent encryption key and the selected Google/Microsoft OAuth registration. Register `<public-origin>/api/v1/oauth/callback` exactly.
2. Provision the workspace with the operator CLI and distribute the initial administrator invitation privately.
3. The admin signs in with the source-associated account, authorizes the shared ingestion connection, and configures readable folder IDs.
4. Sync supported documents. Current live sync is manual bounded full reconciliation, not a scheduled change feed.
5. Save an approved OpenAI/Anthropic provider configuration and activate it. Keys are write-only. Account/model eligibility must be tested separately with the operator's real account.
6. Invite members. Google members require the matching verified Workspace account; Microsoft invitations require the expected directory object ID. Invitation links are one-time, expire in seven days, and can be revoked. The app does not send email.

## Reconnect and source changes

Expired/revoked member authorization requires source sign-in again. Expired/revoked ingestion authorization requires an admin to reconnect the shared connection. Never substitute the admin credential for a member read check.

Changing roots invalidates the previous scope generation and makes removed documents unavailable before a new sync. A failed or partial discovery does not apply reconciliation deletions. Unsupported documents are skipped with a generic coverage warning; narrow the roots if folder/item/text limits are reached.

Disconnecting the source disables its grants and dependent disclosure. Switching source signs everyone out and invalidates old grants, OAuth/invitations, pending work, and answers/citations. Switching and creation of the new admin recovery invitation are atomic. The initiating admin follows the returned new-provider invitation; members receive new invitations.

If an invitation expires before the first admin signs in, use the operator provisioning/recovery workflow to establish a usable admin path; do not manually alter document access rows. An operator can issue a replacement link for an existing workspace:

```sh
.venv/bin/python -m app.cli invite-admin --workspace '<workspace-id>' --admin-email admin@example.com
```

For SharePoint also pass `--directory-subject '<administrator-object-uuid>'`. This privileged command is operator-only, has no public endpoint, and should be recorded under the client's operational policy. It issues an invitation; it does not reactivate removed memberships or silently promote existing members. Use the expected initial/new-generation admin identity, an existing active admin, or a new authorized account.

## Provider changes

Activation selects one configuration atomically. Switching affects new requests; in-flight requests retain their recorded configuration unless it is rotated, revoked, or deleted. Rotation/deletion invalidates the saved version/credential. Deleting the active configuration clears activation and disables new chat until another configuration is activated. There is no automatic provider fallback.

Keep the credential-encryption key outside the database and preserve it across restarts. Losing it makes saved tokens/API keys unreadable. Database credentials and operator infrastructure access are separate from workspace membership. Root-key rotation tooling is a remaining production milestone.

## Acceptance and limits

Current supported content is UTF-8 text/Markdown, Google Docs text exports, extractable PDFs, and DOCX text. Binary parser processes have CPU/memory/output bounds and receive no API credentials; this is not a complete parser sandbox. Unsupported/encrypted/malformed/oversized/empty documents cannot establish evidence.

Before production, use real users with distinct direct/group/inherited rights and test revocation before generation, release, history, citations, and replay for the chosen source. Test restricted download/protected content, tenant/organization checks, and consent refresh. Exercise actual configured generation accounts. Also complete retention, backup/restore, distributed request execution, budgets, and operational acceptance. Production startup remains gated while these requirements are unaccepted.

See [verification](../verification.md) and [implementation status](../implementation-status.md) for evidence and outstanding work.

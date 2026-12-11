# ADR-013: Frontend request ownership and React boundaries

Date: 2026-10-09
Status: Accepted

The single application component mixed session, private conversations, streaming answers, citation reads, source mutations, and administrator pages. Delayed callbacks could replace newer state or continue a workflow under a later persona.

Use a session-owned API client and key each authenticated workspace by the session generation. Expiring a client clears its CSRF token and aborts its pending transport; it cannot issue subsequent requests. Validate successful response shapes before publishing React state. OpenAPI-generated definitions remain the compile-time contract.

Separate session, metadata, chat, and citation hooks from rendering components. Guard submissions synchronously and bind reads, streams, and cancellation responses to their request/selection generations. History and citations always fetch fresh. Keep server-dependent writes ordered; run independent metadata and detail reads concurrently.

The composer owns draft/source selection, and a memoized conversation thread avoids subscribing to each keystroke. React Activity preserves composer state while settings are visible. This retains hidden chat DOM within the same session; logout replaces the entire workspace. No private data is persisted in browser storage.

Sources, providers, and activity pages use static React.lazy imports with Suspense and a recoverable error boundary. Page reads abort on unmount. Citations use a closable loading dialog with Escape, focus containment, and focus restoration. Answer and excerpt text remain escaped.

Keep public typed Lucide imports and existing dependencies. The main bundle grows slightly with lifecycle and validation logic; optional pages are separate chunks, but no runtime performance or initial-download reduction is claimed. Existing CSS and its import order are preserved.

A fresh independent review identified cancellation ownership and successful-response validation defects. Regression tests reproduced both before their fixes and passed afterward. Client cancellation does not roll back mutations already accepted by the server. Real identity/connectors/providers and formal security scans remain separate work.

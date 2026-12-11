# WeaveRAG frontend React refactor

Date: 2026-10-09
Status: Target architecture approved; written specification awaiting review

## Intent

Refactor the existing React/Vite frontend using the project-local Vercel React best-practices skill. Improve maintainability, request concurrency, rendering boundaries, and asynchronous correctness while preserving the current visual design and backend API contract. The user approved the target architecture by saying “do it”.

Scope: frontend/src application code, behavior-focused frontend/browser tests, build configuration only where required, and architecture/verification documentation. Generated API schemas remain derived from the backend. Existing backend behavior and development-only persona/source/provider boundaries remain the acceptance baseline.

## Current implementation and baseline

App.tsx combines session bootstrap, persona login, workspace metadata, navigation, conversation CRUD, request creation, SSE supervision, cancellation, citations, composer state, source controls, and administration pages. api.ts combines a global CSRF token, generic fetch, and SSE event listeners. Pending fetches lack AbortSignal support and stale-response guards. Creating a conversation waits for a sidebar refresh before creating the chat request; source mutations refresh metadata and source details sequentially even though those reads are independent.

The current TypeScript/Vite build passes. Initial production JavaScript is 252.05 kB, 78.47 kB gzip; stylesheet is 21.26 kB, 5.46 kB gzip. These are measured baselines, not promised reductions. Four existing Playwright workflows cover chat/citation/revocation/history, Bob isolation/source gates, administrator sync/activity, and mobile composer layout.

## Architecture

```
frontend/src/
  App.tsx
  api/
    client.ts
    events.ts
    types.ts
  hooks/
    useSession.ts
    useWorkspace.ts
    useChat.ts
    useCitation.ts
  components/
    Wordmark.tsx
    LoginPage.tsx
    WorkspaceShell.tsx
    Sidebar.tsx
    ConversationThread.tsx
    Composer.tsx
    CitationDialog.tsx
    ErrorBanner.tsx
  pages/
    SourcesPage.tsx
    ProvidersPage.tsx
    ActivityPage.tsx
  generated/api.ts
```

App.tsx coordinates authenticated shell/navigation and hook composition. Hooks own state and side-effect lifetimes; components render focused views and emit typed intent callbacks. Pages own their page-specific reads and mutations. Generated schemas are the source of API types. Avoid barrel exports and speculative abstractions; combine small units only if they share one clear responsibility.

Keep Vite and React 19.3.0. Use React.lazy and Suspense for optional pages rather than importing Next.js infrastructure. Preserve current CSS classes/layout and native React escaping of answers/excerpts; do not introduce HTML/Markdown rendering that changes the trust boundary.

## API client and session boundary

Create an explicit API client instance owned by the session hook, with typed methods derived from generated schemas. It stores the current CSRF token internally and accepts AbortSignal for reads and mutations. Keep credentials same-origin and existing HTTP paths/verbs/payloads. Return typed ApiError values with status and a safe display message; handle non-JSON/empty error responses without masking the original HTTP failure.

Session bootstrap owns an AbortController and ignores obsolete results after unmount or a newer login attempt. A 401 means signed out; network/server errors are distinguishable and visible. Persona login has a synchronous in-flight guard and visible pending state to prevent overlapping identities. Successful login updates the client token before authenticated reads start. Logout closes streams, cancels pending reads, clears private UI state/token, and unmounts the authenticated workspace. Failed logout leaves the current session available with a visible error.

The authenticated workspace is keyed by session identity/generation so private conversation/citation/page state cannot survive a persona switch. No private answers, excerpts, sessions, or tokens are persisted to browser storage. Existing cookies remain server-owned.

## Workspace and request concurrency

useWorkspace loads conversation metadata and source grants concurrently. Scope every result to the current session generation; abort superseded loads and discard obsolete results. Expose stable refresh/mutation callbacks where they cross component boundaries. In-flight deduplication may share identical metadata reads within one session, but must not return cached permission-sensitive answer/history/citation content.

When creating a conversation, its ID is a prerequisite for the request. After that creation succeeds, sidebar refresh and request submission are independent and may proceed concurrently. A sidebar read failure must not prevent a valid chat request from running; surface it as a separate workspace error. After a source mutation completes, metadata refresh and page detail reload run concurrently. Keep writes ordered according to actual dependencies, including enqueue then demo job execution.

Fresh history is fetched every time a conversation is selected. Selecting another conversation or starting a new one invalidates/aborts the previous history and citation reads. Only the latest selected conversation can update visible turns. Permission changes retain the existing requirement that reopened history/citations are checked by the backend; no stale history cache can restore a revoked answer.

## Chat and SSE lifecycle

useChat owns active conversation ID, turns, request state, SSE handle, stage/error, and request epoch. Composer owns draft/source selection so typing does not rerender the full thread. Use functional state updates for turns and refs for transient request handles and synchronous in-flight guards; retain render state for visible busy/status changes.

Guard submissions synchronously before the first await. Prevent duplicate request creation from rapid clicks/Enter. Preserve one backend idempotency key for a single submission rather than generating a new key during transport retries; this refactor need not add automatic retries. Capture the submitted source IDs/question so later composer changes cannot change an in-flight request.

The SSE adapter returns an explicit close function and discriminated events for stage, completed, failed, cancelled, and connection interruption. Validate expected payload shape at the boundary before accessing it. Malformed JSON/events close the stream and surface a safe error instead of throwing an uncaught listener exception. Native EventSource handles keepalive comments. Streams are closed on completion, failure, cancellation, new session, and unmount. Epoch checks ignore callbacks from an obsolete stream.

Cancellation is available only after a request ID exists; while preparation is pending, show a pending state rather than sending a cancel request with an empty identifier. After the backend confirms cancellation, close that stream, update only its matching turn, and reject late completion callbacks. Handle request-start failures coherently and restore the draft when appropriate. Preserve server-owned request status and replay/history behavior.

## Rendering and page loading

Extract components at natural interaction boundaries. Stabilize callbacks and use memoization only where it prevents meaningful thread work; do not blanket-wrap cheap expressions in useMemo. Derive source eligibility/counts from grants during render. Use primitive effect dependencies and cleanup for every asynchronous lifecycle. Scrolling depends on new turns/request stages rather than unrelated composer input.

Load SourcesPage, ProvidersPage, and ActivityPage through statically analyzable lazy imports with an accessible loading fallback. Administrator-only pages remain hidden for ordinary personas; the server continues to enforce access. Chunk-load failures receive an error boundary and recoverable message. Preloading on navigation intent may be used when measured useful, without triggering privileged API reads before page activation.

Keep type-safe icon imports. The installed skill warns that Lucide deep paths can lack declarations; do not replace valid public imports with implicit-any private paths merely to satisfy the barrel-import rule. Measure the final module/chunk sizes and explain the actual result.

## Citations and accessibility

useCitation clears old content before each fresh fetch, aborts superseded requests, and checks session/conversation generation before publishing results. Closing the dialog cancels its pending read. The dialog preserves Escape/backdrop close, initial focus, focus containment, and return focus to the triggering control when it still exists. Keep current accessible button/textarea/select labels and status/error announcements. Preserve mobile viewport fit and source controls.

## Validation

1. Keep all four existing real-backend Playwright workflows passing.
2. Add controlled-response browser tests for out-of-order conversation/citation reads, rapid duplicate submission, cancellation with late completion, logout/persona state clearing, and malformed SSE/error responses. Intercept only the transport boundary needed to control timing; assert visible behavior and real outgoing requests.
3. Verify initial conversation refresh does not block request creation and source metadata/details reads start concurrently after mutation.
4. Verify stream/read cleanup when a feature unmounts or session changes; no late callback updates the new workspace.
5. Verify citation keyboard behavior and mobile composer constraints.
6. Run TypeScript production build and examine optional page chunks and initial bundle measurements. Do not claim a performance improvement from component extraction alone.
7. Run the backend regression suite to confirm the preserved integration contract and regenerate API types only if needed.
8. Obtain the fresh whole-change review required by the selected Superpowers execution workflow. Document actual acceptance results and any environment-dependent limitations.

## Risks and non-goals

Highest risks: introducing stale private UI after identity/navigation changes, losing SSE cleanup, accidental request duplication, breaking source-mutation read ordering, and changing accessible behavior during extraction. The lifecycle and race tests target these directly.

This is a frontend refactor, not a redesign or a Next.js migration. It adds no provider/connector readiness, production identity, answer caching, browser credential storage, or external deployment. Backend authorization remains authoritative. Formal Codex Security scan availability is separate from this work.

## Review record

Self-review: purpose, scope, module responsibilities, session/request generations, concurrency dependencies, rendering constraints, and acceptance criteria are explicit. No unresolved placeholders. Written-spec review precedes implementation planning under the requested Superpowers workflow.

Implementation status: completed 2026-10-09. See ADR-013 and docs/verification.md for acceptance evidence and measured bundle tradeoffs.

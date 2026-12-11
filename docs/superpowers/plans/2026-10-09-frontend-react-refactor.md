# Frontend React Refactor Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:executing-plans for native execution, or superpowers:subagent-driven-development if selected. Track the steps below.

**Goal:** Refactor the existing frontend into focused hooks/components with correct request lifetimes, reduced waterfalls, and optional page chunks, preserving its visual design and permission behavior.

**Architecture:** A session-owned typed API client supplies transport to workspace/chat/citation hooks. A keyed authenticated workspace isolates private state; focused components render those hooks. Settings pages load through React.lazy/Suspense.

**Tech Stack:** React 19.3.0, TypeScript 5.9.3, Vite 8.3.4, existing Lucide icons and Playwright 1.64.0. Keep current dependencies unless a concrete required test cannot use them.

**Spec:** `docs/superpowers/specs/2026-10-09-frontend-react-refactor-design.md`

## Global Constraints

- Preserve current CSS layout/classes, accessible labels, and all backend paths/verbs/payloads.
- Generated backend schemas remain the API type source. Render answers/excerpts as escaped text.
- Never persist private answers/excerpts, CSRF tokens, or sessions in browser storage.
- History and citations always fetch fresh; metadata deduplication is scoped to one session and in-flight work only.
- Abort obsolete reads and reject stale callbacks using session/selection/request generations.
- Keep actual write dependencies ordered; parallelize only independent reads or post-creation work.
- Use React.lazy/Suspense, not Next.js APIs; retain type-safe public icon imports.
- Measure bundle results against 252.05 kB JS / 78.47 kB gzip; do not promise an arbitrary reduction.
- No backend feature changes, production integration, deployment, or formal security-scan claims.
- Existing source is untracked; preserve a filesystem baseline for review. Do not invent Git author identity.

## Review Focus

1. A delayed previous session/history/citation response arrives after navigation: it must not populate the current workspace.
2. Two submission events happen before React rerenders: only one backend request may be created.
3. Cancellation succeeds while completion is queued: the matching turn stays cancelled and its stream closes.
4. HTTP/SSE data is malformed or a lazy chunk fails: show a recoverable safe error rather than an uncaught exception.
5. Logout or unmount occurs during pending work: private state and stream/read callbacks must be cleared or invalidated.

## Task 1: Typed API transport and SSE lifecycle

**Files:** Create `frontend/src/api/{client,events,types}.ts`; adapt `frontend/src/api.ts` only if compatibility imports are needed; create `frontend/tests/frontend-lifecycle.spec.ts`.

**Interfaces:** `ApiClient` owns CSRF state and supplies `request<T>(path: string, method?: HttpMethod, body?: unknown, signal?: AbortSignal): Promise<T>` plus generated-schema endpoint helpers. `ApiError` exposes HTTP status and safe message. `subscribeAnswer(path: string, handlers: AnswerEventHandlers): () => void` supplies typed stage/completed/failed/cancelled/interrupted callbacks and closes idempotently.

- [x] Add controlled-transport browser tests for non-JSON HTTP errors and malformed completed SSE data; assert visible safe errors and usable retry controls.
- [x] Run the new tests against the current app and confirm failures reflect missing error handling.
- [x] Implement typed fetch/error handling, AbortSignal support, explicit client token ownership, and guarded SSE parsing/cleanup. Accept only required payload shapes; preserve named-event wire behavior.
- [x] Run new transport tests and TypeScript build; verify the existing real-backend chat workflow remains compatible.

## Task 2: Session-owned workspace and metadata hook

**Files:** Create `frontend/src/hooks/{useSession,useWorkspace}.ts`, `frontend/src/components/{Wordmark,LoginPage,WorkspaceShell,Sidebar,ErrorBanner}.tsx`; reduce session/shell logic in `App.tsx`.

**Interfaces:** `useSession()` returns session/loading/loginPending/error, the stable ApiClient, `signIn(subject): Promise<void>`, and `signOut(): Promise<void>`. `useWorkspace(client, sessionKey)` returns conversations/grants/loading/error and `refresh(): Promise<void>`. Authenticated workspace is keyed by identity/generation and accepts the client/session plus sign-out intent.

- [x] Add tests for delayed bootstrap versus newer login, rapid persona clicks, logout followed by another persona, and obsolete metadata results; assert current identity and cleared private UI.
- [x] Run tests for expected failures, then implement session guards/controllers and keyed workspace cleanup. A bootstrap 401 means signed out; network/server errors remain visible.
- [x] Extract shell/sidebar/login components and concurrent metadata reads. Use primitive lifecycle dependencies and session-scoped in-flight deduplication where needed.
- [x] Run lifecycle tests, existing Bob/admin workflows, and TypeScript build.

## Task 3: Chat hook, composer, and conversation thread

**Files:** Create `frontend/src/hooks/useChat.ts`, `frontend/src/components/{Composer,ConversationThread}.tsx`; connect them through WorkspaceShell; extend lifecycle tests.

**Interfaces:** `useChat(client, sessionKey, refresh)` owns active conversation, turns, stage/error, request state and methods `openConversation(id)`, `newConversation()`, `submit(question, sourceIds)`, `cancel()`, and `deleteActive()`. Composer owns draft/source selection and emits a typed submission. ConversationThread receives turns/status and callbacks, avoiding subscriptions to composer input.

- [x] Add delayed out-of-order history tests and rapid duplicate-send tests; record outgoing request counts and assert the latest selected conversation remains visible.
- [x] Add cancellation-during-delayed-completion and unmount-during-stream tests; assert matching turn state and absence of late answers.
- [x] Run tests for expected failures. Implement synchronous submission guard, request epochs, matching-turn functional updates, stream cleanup, abortable fresh history, and coherent preparation/cancellation states.
- [x] Remove the creation waterfall: after conversation creation, sidebar refresh and request submission proceed independently. Add a delayed-sidebar-response test proving chat starts without waiting.
- [x] Extract composer/thread and preserve draft restoration, source capture, keyboard composition handling, and scrolling behavior.
- [x] Run chat lifecycle tests, existing chat/revocation/mobile workflows, and build.

## Task 4: Citation hook and accessible dialog

**Files:** Create `frontend/src/hooks/useCitation.ts`, `frontend/src/components/CitationDialog.tsx`; extend lifecycle tests.

**Interfaces:** `useCitation(client, sessionKey, conversationId)` returns citation/loading/error and `open(id, trigger?)`/`close()`. Every opening performs a fresh read; selection/session changes invalidate pending work. CitationDialog receives verified content, close intent, and focus-return target.

- [x] Add reversed citation-response timing and close-before-response tests; assert stale/closed content never reappears.
- [x] Add keyboard tests for initial focus, Escape, containment, and focus restoration to an existing trigger.
- [x] Run tests for expected failures; implement cancellation/epoch checks and extracted dialog without changing escaped rendering or backend rechecks.
- [x] Run citation/lifecycle and existing revocation workflows plus build.

## Task 5: Lazy settings pages and parallel post-mutation refresh

**Files:** Create `frontend/src/pages/{SourcesPage,ProvidersPage,ActivityPage}.tsx`; add a focused loading/error boundary component; finish reducing App.tsx/WorkspaceShell; extend lifecycle tests.

**Interfaces:** SourcesPage receives client/grants/refresh and error reporting; page-owned source/document reads accept cancellation. ProvidersPage and ActivityPage receive client and own their fetch lifetimes. Module-level React.lazy imports and Suspense supply optional page boundaries; chunk errors have a retry/reload path.

- [x] Add tests navigating away during delayed page reads and a source mutation whose metadata read is paused; prove source detail reload starts independently and obsolete pages do not display late data.
- [x] Run tests for expected failures. Extract pages and preserve actual sync enqueue-then-run ordering, grant selection/reconnect behavior, notices, and admin gating.
- [x] Run post-mutation metadata refresh/detail reload concurrently. Add lazy imports and an accessible loading fallback/error boundary.
- [x] Verify production build produces separate optional-page chunks. Record initial JS/gzip and total optional chunk sizes; retain public Lucide imports if deep paths lack declared types.
- [x] Run all four original workflows and new page lifecycle tests.

## Task 6: Final acceptance, review, and documentation

**Files:** Update `README.md`, `docs/verification.md`, and `docs/adr/013-frontend-react-refactor.md`; update approved spec/plan status after acceptance.

- [x] Run TypeScript/Vite production build and the complete Playwright suite against the real backend with disposable demo data. Include all lifecycle regression tests.
- [x] Run the backend regression suite; confirm API generation remains compatible and backend behavior was unchanged.
- [x] Compare desktop/mobile layouts with the baseline screenshots and existing UI controls. Record measured bundle results without unsupported runtime-performance claims.
- [x] Obtain one fresh whole-change review under the selected execution skill, using a filesystem baseline if Git history cannot represent untracked source. Resolve substantive findings and verify the full suite after source fixes.
- [x] Record actual verification, architectural choices, any deferred minor findings, and service/security-scan limits. Keep the branch/workspace reviewable; commit only requested changes if Git author identity is available.

## Self-review and handoff

Spec coverage: transport/SSE (1), identity and workspace ownership (2), request/conversation/rendering boundaries (3), citations/accessibility (4), settings/concurrency/chunks (5), acceptance/documentation (6). All five Review Focus conditions have tests in their owning tasks. Hook interfaces share the session-owned client and generation boundary consistently. The four existing backend-backed workflows remain acceptance requirements.

Completed through approved native execution and one fresh whole-change review. Final acceptance: 22 browser tests, 61 backend tests, Ruff, production build, API generation, and desktop/mobile inspection. Review findings corrected and regression-tested. Changes remain uncommitted because Git author identity is unset.

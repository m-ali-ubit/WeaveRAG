# Development and permission checks

1. Run the setup/migration/start commands in README.md. Readiness fails if tables are absent.
2. Select Alice and ask about purchasing. Open a citation and note the supporting policy.
3. Go to Connected sources, set your purchasing permission to Deny or Unknown, and reopen the old conversation. The entire dependent answer is unavailable, with no old title/snippet in its citation response.
4. Set Allow again to restore synthetic source permission. A disconnected/reconnected grant has a different generation, so old grant-dependent messages remain hidden.
5. Sign out, select Bob, and ask about the confidential expansion budget. No answer/title/excerpt from Alice's budget may appear.
6. Select Administrator. Operational activity contains actions/IDs/status/time, never private queries or document titles. Administrator knowledge is restricted to the handbook.
7. Run a demo sync; repeated processing must not create new revision/chunk rows. Disconnect after enqueueing: the stale generation must cancel the job.

The dev “Run sync” control executes the persisted job synchronously for machines without Redis. Compose uses the Celery outbox dispatcher. Both share the same idempotent handler.

If source access cannot be checked, exclude content. Never repair an access failure by changing the user's permission edge or enabling a privileged source token.

If the API restarts while a request is running, it marks it interrupted rather than rerunning generation. Reopen history to inspect status and explicitly issue a new request. Do not automatically retry an uncertain billable request when real providers are later introduced.

To regenerate the API contract after schema changes, use `make types`. Commit both generated files. Do not edit generated TypeScript independently.

## Backend development boundaries

Add HTTP adaptations under `app/routers`, workflow rules under `app/operations`, consumer Protocols under `app/ports`, and transactional SQL under `app/db`. Wire implementations in `app/composition.py`; worker entrypoints reuse that composition. Do not import ORM/framework code into operations or return ORM objects from repository calls. Use the explicit async persistence adapter for blocking work called by async operations.

To substitute a test provider/connector, use `create_container(settings, sessions=..., provider=..., connector=...)` and `create_app(container=container)`. The former `app.state.rag` reference remains available for existing regression fixtures, but new tests should use explicit injection.

Run `make test`, `make types`, and browser tests after contract changes. `test_architecture.py` guards dependency direction. Native SSE ownership checks belong in pre-response dependencies. See ADR-012 for transactions and source eligibility contracts.

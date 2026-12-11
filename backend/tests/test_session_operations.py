import pytest
from app.models.errors import ApplicationError
from app.models.identity import Principal, SessionIdentity


def test_expired_and_inactive_sessions_cannot_authenticate():
    from app.operations.sessions import SessionOperations

    class IdentityStore:
        identity = SessionIdentity(
            Principal("u", "alice", "Alice", "user", True), "csrf", 9
        )

        def load_session_identity(self, hashed):
            return self.identity

    store = IdentityStore()
    operations = SessionOperations(store, 8, clock=lambda: 10)
    with pytest.raises(ApplicationError) as error:
        operations.authenticate("token", "csrf", False)
    assert error.value.status == 401
    store.identity = SessionIdentity(
        Principal("u", "alice", "Alice", "user", False), "csrf", 20
    )
    with pytest.raises(ApplicationError):
        operations.authenticate("token", "csrf", False)


def test_csrf_and_admin_policies_are_testable_without_http():
    from app.operations.sessions import SessionOperations

    class IdentityStore:
        def load_session_identity(self, hashed):
            return SessionIdentity(
                Principal("u", "alice", "Alice", "user", True), "csrf", 20
            )

    operations = SessionOperations(IdentityStore(), 8, clock=lambda: 10)
    assert operations.authenticate("token", "", False).id == "u"
    with pytest.raises(ApplicationError) as error:
        operations.authenticate("token", "wrong", True)
    assert error.value.status == 403
    with pytest.raises(ApplicationError) as error:
        operations.require_admin(operations.authenticate("token", "csrf", True))
    assert error.value.status == 403


def test_login_and_logout_use_hashed_tokens_and_expiry():
    from app.operations.sessions import SessionOperations

    class IdentityStore:
        saved = None
        deleted = None

        def find_active_subject(self, subject):
            return Principal("u", "alice", "Alice", "user", True)

        def create_session(self, hashed, user_id, csrf, expires_at):
            self.saved = (hashed, user_id, csrf, expires_at)

        def delete_session(self, hashed):
            self.deleted = hashed

    store = IdentityStore()
    values = iter(["opaque-token", "csrf-token"])
    result = SessionOperations(
        store, 8, clock=lambda: 100, token_factory=lambda: next(values)
    ).login("alice")
    assert result.token == "opaque-token"
    assert result.view.csrf_token == "csrf-token"
    assert store.saved == (
        "84d3f23da9b5f51b3269566eff05d3fb23607eeef89567f9cd280b90ca0dbc5c",
        "u",
        "csrf-token",
        28900,
    )
    SessionOperations(store, 8).logout(result.token)
    assert store.deleted == store.saved[0]

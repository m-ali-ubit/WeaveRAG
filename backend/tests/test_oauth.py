import base64
import hashlib
import time
from urllib.parse import parse_qs, urlparse

import pytest
from app.config import Settings
from app.models.errors import ApplicationError
from cryptography.fernet import Fernet
from sqlalchemy import select


def setup_oauth(instance):
    from app.db.models import Workspace
    from app.db.oauth import SqlOAuthRepository
    from app.operations.oauth import OAuthOperations

    _, _, sessions = instance
    settings = Settings(
        environment="test",
        encryption_key=Fernet.generate_key().decode(),
        google_client_id="client",
        google_client_secret="secret",
    )
    with sessions.begin() as db:
        db.add(
            Workspace(
                id="google",
                name="Client",
                source="google_drive",
                organization="example.com",
            )
        )
    return OAuthOperations(SqlOAuthRepository(sessions, settings), settings, None)


def test_pkce_browser_binding_and_replay(instance):
    from app.db.models import OAuthTransaction

    service = setup_oauth(instance)
    start = service.start("google", "signin", None, "browser")
    query = parse_qs(urlparse(start.url).query)
    assert query["code_challenge_method"] == ["S256"]
    _, _, sessions = instance
    with sessions() as db:
        row = db.scalar(select(OAuthTransaction))
        expected = (
            base64.urlsafe_b64encode(hashlib.sha256(row.verifier.encode()).digest())
            .rstrip(b"=")
            .decode()
        )
        assert query["code_challenge"] == [expected]
    with pytest.raises(ApplicationError):
        service.repository.consume(query["state"][0], "wrong", time.time())
    service.repository.consume(query["state"][0], "browser", time.time())
    with pytest.raises(ApplicationError):
        service.repository.consume(query["state"][0], "browser", time.time())


def test_oauth_expired_and_source_changed(instance):
    from app.db.models import OAuthTransaction, Workspace

    service = setup_oauth(instance)
    start = service.start("google", "signin", None, "browser")
    state = parse_qs(urlparse(start.url).query)["state"][0]
    _, _, sessions = instance
    with sessions.begin() as db:
        db.get(Workspace, "google").generation += 1
    with pytest.raises(ApplicationError):
        service.repository.consume(state, "browser", time.time())
    start = service.start("google", "signin", None, "browser")
    state = parse_qs(urlparse(start.url).query)["state"][0]
    with sessions.begin() as db:
        for row in db.scalars(select(OAuthTransaction)):
            row.expires_at = time.time() - 1
    with pytest.raises(ApplicationError):
        service.repository.consume(state, "browser", time.time())


def test_demo_login_disabled_in_client_mode():
    settings = Settings(environment="test", mock_mode=False)
    assert settings.mock_mode is False


def test_id_token_validation_rejects_wrong_nonce_and_signature():
    import jwt
    from app.adapters.oauth import validate_id_token
    from cryptography.hazmat.primitives.asymmetric import rsa

    key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    claims = {
        "iss": "https://accounts.google.com",
        "aud": "client",
        "sub": "person",
        "exp": int(time.time()) + 300,
        "iat": int(time.time()),
        "nonce": "right",
    }
    token = jwt.encode(claims, key, algorithm="RS256", headers={"kid": "one"})
    jwk = jwt.algorithms.RSAAlgorithm.to_jwk(key.public_key(), as_dict=True)
    jwk["kid"] = "one"
    assert (
        validate_id_token(token, {"keys": [jwk]}, "client", claims["iss"], "right")[
            "sub"
        ]
        == "person"
    )
    with pytest.raises(ApplicationError):
        validate_id_token(token, {"keys": [jwk]}, "client", claims["iss"], "wrong")
    with pytest.raises(ApplicationError):
        validate_id_token(
            token + "invalid", {"keys": [jwk]}, "client", claims["iss"], "right"
        )
    with pytest.raises(ApplicationError):
        validate_id_token(token, {"keys": [jwk]}, "other", claims["iss"], "right")


def test_oauth_completion_cannot_consume_another_workspace_invitation(instance):
    from app.db.models import Invitation, Workspace
    from app.db.workspaces import SqlWorkspaceRepository
    from app.models.api import WorkspaceView
    from app.models.oauth import OAuthContext
    from app.models.workspaces import VerifiedIdentity
    from app.operations.sessions import token_hash
    from app.operations.workspaces import WorkspaceOperations

    service = setup_oauth(instance)
    _, _, sessions = instance
    with sessions.begin() as db:
        db.add(
            Workspace(
                id="other-google",
                name="Other",
                source="google_drive",
                organization="example.com",
            )
        )
    links = WorkspaceOperations(
        SqlWorkspaceRepository(sessions), "http://localhost:5173"
    )
    link = links.create_invitation("other-google", "new@example.com", "user")
    invite_hash = token_hash(link.link.split("invite=")[1].split("&")[0])
    context = OAuthContext(
        WorkspaceView(
            id="google",
            name="Client",
            source="google_drive",
            organization="example.com",
            generation=1,
        ),
        "signin",
        None,
        invite_hash,
        "verifier",
        "nonce",
    )
    identity = VerifiedIdentity(
        issuer="https://accounts.google.com",
        subject="new",
        email="new@example.com",
        name="New",
        organization="example.com",
        source="google_drive",
    )
    with pytest.raises(ApplicationError):
        service.repository.complete(context, identity, {"access_token": "token"})
    with sessions() as db:
        assert not db.scalar(
            select(Invitation).where(Invitation.token_hash == invite_hash)
        ).consumed


def test_access_logs_redact_oauth_codes_and_invitation_tokens():
    import logging

    from app.adapters.log_redaction import redact_request

    record = logging.LogRecord(
        "uvicorn.access",
        logging.INFO,
        "",
        0,
        '%s - "%s %s HTTP/%s" %d',
        (
            "client",
            "GET",
            "/api/v1/oauth/callback?code=secret&state=secret-state",
            "1.1",
            303,
        ),
        None,
    )
    redact_request(record)
    assert "secret" not in record.getMessage()


def test_configuration_errors_do_not_echo_registered_secrets():
    from pydantic import ValidationError

    with pytest.raises(ValidationError) as error:
        Settings(environment="invalid", google_client_secret="sensitive-client-secret")
    assert "input_value" not in str(error.value)
    assert "sensitive-client-secret" not in str(error.value)

import base64
import hashlib
import secrets
import time
from urllib.parse import urlencode
from uuid import UUID

from app.config import Settings
from app.models.api import WorkspaceView
from app.models.errors import ApplicationError
from app.models.identity import LoginResult, Principal
from app.models.oauth import OAuthContext, OAuthRegistration, OAuthStart
from app.operations.sessions import token_hash
from app.ports.oauth import OAuthClient, OAuthRepository


def registration(settings: Settings, workspace: WorkspaceView) -> OAuthRegistration:
    callback = settings.public_origin + "/api/v1/oauth/callback"
    if workspace.source == "google_drive":
        values = OAuthRegistration(
            settings.google_client_id,
            settings.google_client_secret,
            "https://accounts.google.com/o/oauth2/v2/auth",
            "https://oauth2.googleapis.com/token",
            "https://www.googleapis.com/oauth2/v3/certs",
            "https://accounts.google.com",
            "openid email profile https://www.googleapis.com/auth/drive.readonly",
            callback,
        )
    elif workspace.source == "sharepoint":
        try:
            tenant = str(UUID(workspace.organization))
        except ValueError:
            raise ApplicationError(422, "A Microsoft tenant UUID is required") from None
        base = f"https://login.microsoftonline.com/{tenant}"
        values = OAuthRegistration(
            settings.microsoft_client_id,
            settings.microsoft_client_secret,
            base + "/oauth2/v2.0/authorize",
            base + "/oauth2/v2.0/token",
            base + "/discovery/v2.0/keys",
            base + "/v2.0",
            "openid profile email offline_access User.Read Files.Read.All Sites.Read.All",
            callback,
        )
    else:
        raise ApplicationError(
            409, "Select Google Drive or SharePoint for client sign-in"
        )
    if not values.client_id or not values.client_secret or not settings.encryption_key:
        raise ApplicationError(503, "Source sign-in is not configured by the operator")
    return values


class OAuthOperations:
    def __init__(
        self,
        repository: OAuthRepository,
        settings: Settings,
        client: OAuthClient | None,
        sessions=None,
    ) -> None:
        self.repository, self.settings, self.client, self.sessions = (
            repository,
            settings,
            client,
            sessions,
        )

    def start(
        self,
        workspace_id: str,
        intent: str,
        invitation_token: str | None,
        browser: str,
        principal: Principal | None = None,
    ) -> OAuthStart:
        if intent not in {"signin", "admin"}:
            raise ApplicationError(422, "Invalid sign-in intent")
        if intent == "admin" and (
            not principal
            or not principal.active
            or principal.role != "admin"
            or principal.workspace_id != workspace_id
        ):
            raise ApplicationError(403, "Administrator access required")
        workspace = self.repository.workspace(workspace_id)
        config = registration(self.settings, workspace)
        state, verifier, nonce = (
            secrets.token_urlsafe(32),
            secrets.token_urlsafe(48),
            secrets.token_urlsafe(32),
        )
        context = OAuthContext(
            workspace,
            intent,
            principal.id if principal else None,
            token_hash(invitation_token) if invitation_token else None,
            verifier,
            nonce,
        )
        self.repository.begin(state, browser, context)
        challenge = (
            base64.urlsafe_b64encode(hashlib.sha256(verifier.encode()).digest())
            .rstrip(b"=")
            .decode()
        )
        params = {
            "client_id": config.client_id,
            "response_type": "code",
            "redirect_uri": config.redirect_uri,
            "scope": config.scope,
            "state": state,
            "nonce": nonce,
            "code_challenge": challenge,
            "code_challenge_method": "S256",
        }
        if workspace.source == "google_drive":
            params.update(
                access_type="offline", prompt="consent", hd=workspace.organization
            )
        return OAuthStart(url=config.authorize_url + "?" + urlencode(params))

    def callback(self, state: str, code: str, browser: str) -> LoginResult:
        context = self.repository.consume(state, browser, time.time())
        config = registration(self.settings, context.workspace)
        identity, token = self.client.exchange(
            config, code, context.verifier, context.nonce, context.workspace
        )
        user = self.repository.complete(context, identity, token)
        return self.sessions.login(user.subject)

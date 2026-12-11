import secrets
import time

import httpx
import jwt

from app.models.api import WorkspaceView
from app.models.errors import ApplicationError
from app.models.oauth import OAuthRegistration
from app.models.workspaces import VerifiedIdentity


def validate_id_token(
    token: str, jwks: dict, audience: str, issuer: str, nonce: str
) -> dict:
    try:
        header = jwt.get_unverified_header(token)
        matches = [
            k
            for k in jwks["keys"]
            if k.get("kid") == header.get("kid") and k.get("kty") == "RSA"
        ]
        if len(matches) != 1 or header.get("alg") != "RS256":
            raise ValueError("Unapproved signing key")
        key = jwt.PyJWK.from_dict(matches[0], algorithm="RS256").key
        claims = jwt.decode(
            token,
            key,
            algorithms=["RS256"],
            audience=audience,
            issuer=issuer,
            options={"require": ["exp", "iat", "sub", "iss", "aud", "nonce"]},
            leeway=30,
        )
        if not secrets.compare_digest(str(claims["nonce"]), nonce):
            raise ValueError("Wrong nonce")
        if (
            isinstance(claims["aud"], list)
            and len(claims["aud"]) > 1
            and claims.get("azp") != audience
        ):
            raise ValueError("Wrong authorized party")
        return claims
    except (jwt.PyJWTError, ValueError, KeyError, TypeError):
        raise ApplicationError(401, "Identity verification failed") from None


class VendorOAuthClient:
    def __init__(self, transport: httpx.BaseTransport | None = None) -> None:
        self.transport = transport

    def exchange(
        self,
        registration: OAuthRegistration,
        code: str,
        verifier: str,
        nonce: str,
        workspace: WorkspaceView,
    ) -> tuple[VerifiedIdentity, dict]:
        try:
            with httpx.Client(timeout=20, transport=self.transport) as client:
                response = client.post(
                    registration.token_url,
                    data={
                        "grant_type": "authorization_code",
                        "code": code,
                        "code_verifier": verifier,
                        "client_id": registration.client_id,
                        "client_secret": registration.client_secret,
                        "redirect_uri": registration.redirect_uri,
                    },
                )
                response.raise_for_status()
                token = response.json()
                keys = client.get(registration.jwks_url)
                keys.raise_for_status()
                claims = validate_id_token(
                    token["id_token"],
                    keys.json(),
                    registration.client_id,
                    registration.issuer,
                    nonce,
                )
                if workspace.source == "google_drive":
                    if (
                        claims.get("email_verified") is not True
                        or claims.get("hd", "").lower()
                        != workspace.organization.lower()
                    ):
                        raise ApplicationError(
                            401,
                            "A verified account in the configured Google organization is required",
                        )
                    subject, email = claims["sub"], claims["email"]
                else:
                    if claims.get(
                        "tid", ""
                    ).lower() != workspace.organization.lower() or not claims.get(
                        "oid"
                    ):
                        raise ApplicationError(401, "Microsoft tenant mismatch")
                    profile = client.get(
                        "https://graph.microsoft.com/v1.0/me",
                        params={"$select": "id,displayName,mail"},
                        headers={"Authorization": f"Bearer {token['access_token']}"},
                    )
                    profile.raise_for_status()
                    profile = profile.json()
                    if profile.get("id") != claims["oid"]:
                        raise ApplicationError(401, "Microsoft identity mismatch")
                    subject, email = claims["oid"], profile.get("mail") or ""
                token["expires_at"] = time.time() + int(token.get("expires_in", 3600))
                token.pop("id_token", None)
                return (
                    VerifiedIdentity(
                        issuer=claims["iss"],
                        subject=subject,
                        email=email,
                        name=claims.get("name") or email or subject,
                        organization=workspace.organization,
                        source=workspace.source,
                    ),
                    token,
                )
        except (httpx.HTTPError, KeyError, ValueError, TypeError):
            raise ApplicationError(
                401, "Source sign-in failed; try reconnecting"
            ) from None

    def refresh(self, registration: OAuthRegistration, token: dict) -> dict:
        try:
            with httpx.Client(timeout=20, transport=self.transport) as client:
                response = client.post(
                    registration.token_url,
                    data={
                        "grant_type": "refresh_token",
                        "refresh_token": token["refresh_token"],
                        "client_id": registration.client_id,
                        "client_secret": registration.client_secret,
                    },
                )
                response.raise_for_status()
                refreshed = response.json()
                refreshed["refresh_token"] = refreshed.get(
                    "refresh_token", token["refresh_token"]
                )
                refreshed["expires_at"] = time.time() + int(
                    refreshed.get("expires_in", 3600)
                )
                refreshed.pop("id_token", None)
                return refreshed
        except (httpx.HTTPError, KeyError, ValueError, TypeError):
            raise ApplicationError(
                401, "Source authorization expired; reconnect your account"
            ) from None

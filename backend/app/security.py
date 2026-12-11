"""Compatibility exports for security tools and existing tests."""

from app.adapters.secrets import SecretVault as SecretVault
from app.operations.sessions import token_hash as token_hash
from app.routers.dependencies import authenticate as authenticate
from app.routers.dependencies import require_admin as admin

__all__ = ["SecretVault", "token_hash", "authenticate", "admin"]

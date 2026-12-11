import json

from sqlalchemy import update
from sqlalchemy.orm import Session, sessionmaker

from app.adapters.secrets import SecretVault
from app.db.models import Credential
from app.models.errors import ApplicationError
from app.models.oauth import CredentialSnapshot


def vault_for(key: str) -> SecretVault:
    if not key:
        raise ApplicationError(503, "Credential encryption is not configured")
    return SecretVault(key)


def save_credential(
    db: Session,
    key: str,
    workspace_id: str,
    owner_id: str | None,
    purpose: str,
    value: dict,
) -> Credential:
    row = Credential(
        workspace_id=workspace_id,
        owner_id=owner_id,
        purpose=purpose,
        ciphertext=vault_for(key).encrypt(json.dumps(value), purpose),
    )
    db.add(row)
    db.flush()
    return row


class SqlCredentialRepository:
    def __init__(self, sessions: sessionmaker[Session], key: str) -> None:
        self.sessions, self.key = sessions, key

    def load(self, credential_id: str, workspace_id: str) -> CredentialSnapshot:
        with self.sessions() as db:
            row = db.get(Credential, credential_id)
            if not row or not row.active or row.workspace_id != workspace_id:
                raise ApplicationError(401, "Source authorization is unavailable")
            try:
                value = json.loads(
                    vault_for(self.key).decrypt(row.ciphertext, row.purpose)
                )
            except Exception:
                raise ApplicationError(503, "Credential could not be read") from None
            return CredentialSnapshot(
                row.id, row.workspace_id, row.owner_id, row.purpose, row.version, value
            )

    def replace(self, snapshot: CredentialSnapshot, value: dict) -> bool:
        ciphertext = vault_for(self.key).encrypt(json.dumps(value), snapshot.purpose)
        with self.sessions.begin() as db:
            changed = db.execute(
                update(Credential)
                .where(
                    Credential.id == snapshot.id,
                    Credential.workspace_id == snapshot.workspace_id,
                    Credential.active.is_(True),
                    Credential.version == snapshot.version,
                )
                .values(ciphertext=ciphertext, version=Credential.version + 1)
            )
            return bool(changed.rowcount)

import time

from sqlalchemy.orm import Session

from app.db.models import Audit


def audit(db: Session, owner_id: str, action: str, object_id: str) -> None:
    db.add(
        Audit(
            actor_id=owner_id,
            action=action,
            object_id=object_id,
            result="ok",
            created_at=time.time(),
        )
    )

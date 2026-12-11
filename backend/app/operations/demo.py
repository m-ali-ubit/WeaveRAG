from app.ports.source_permissions import SourcePermissionRepository


class DemoOperations:
    def __init__(self, permissions: SourcePermissionRepository) -> None:
        self.permissions = permissions

    def update_access(self, user_id: str, document_id: str, decision: str) -> None:
        self.permissions.update_own(user_id, document_id, decision)

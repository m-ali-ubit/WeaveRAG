"""HTTP-facing operation contract; no infrastructure resources are exposed."""

from typing import Protocol

from app.config import Settings
from app.operations.admin import AdminOperations
from app.operations.chat import ChatOperations
from app.operations.connections import ConnectionOperations
from app.operations.conversations import ConversationOperations
from app.operations.demo import DemoOperations
from app.operations.grants import GrantOperations
from app.operations.oauth import OAuthOperations
from app.operations.provider_settings import ProviderSettingsOperations
from app.operations.sessions import SessionOperations
from app.operations.workspaces import WorkspaceOperations


class OperationContainer(Protocol):
    provider_settings: ProviderSettingsOperations
    connections: ConnectionOperations
    oauth: OAuthOperations
    workspaces: WorkspaceOperations
    settings: Settings
    identity: SessionOperations
    grants: GrantOperations
    conversations: ConversationOperations
    rag: ChatOperations
    admin: AdminOperations
    demo: DemoOperations

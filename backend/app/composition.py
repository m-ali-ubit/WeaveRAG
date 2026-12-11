"""The only API/worker wiring location that chooses concrete collaborators."""

from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import dataclass

from sqlalchemy import Engine
from sqlalchemy.orm import Session, sessionmaker

from app.adapters.async_persistence import AsyncHistoryRepository, AsyncRagRepository
from app.adapters.connectors import MockSourceConnector
from app.adapters.fixtures import FIXTURES
from app.adapters.generation import ConfiguredGeneration
from app.adapters.google_drive import GoogleDriveSource
from app.adapters.live_connectors import DelegatedSourceConnector
from app.adapters.oauth import VendorOAuthClient
from app.adapters.providers import DemoExtractiveProvider
from app.adapters.sharepoint import SharePointSource
from app.config import Settings
from app.db.connections import SqlConnectionRepository
from app.db.conversations import SqlConversationRepository
from app.db.credentials import SqlCredentialRepository
from app.db.database import database
from app.db.grants import SqlGrantRepository
from app.db.identity import SqlIdentityRepository
from app.db.ingestion import SqlIngestionRepository
from app.db.oauth import SqlOAuthRepository
from app.db.outbox import SqlOutboxRepository
from app.db.provider_settings import SqlProviderSettingsRepository
from app.db.rag import SqlRagRepository
from app.db.source_permissions import SqlSourcePermissions
from app.db.workspaces import SqlWorkspaceRepository
from app.operations.admin import AdminOperations
from app.operations.chat import ChatOperations
from app.operations.connections import ConnectionOperations
from app.operations.conversations import ConversationOperations
from app.operations.credentials import TokenOperations
from app.operations.demo import DemoOperations
from app.operations.grants import GrantOperations
from app.operations.ingestion import IngestionOperations, prepare_document
from app.operations.oauth import OAuthOperations
from app.operations.provider_settings import ProviderSettingsOperations
from app.operations.sessions import SessionOperations
from app.operations.workspaces import WorkspaceOperations
from app.ports.grants import GrantRepository
from app.ports.ingestion import IngestionWorkflow, OutboxRepository
from app.ports.providers import GenerationProvider, SourceConnector
from app.ports.source_permissions import SourcePermissionRepository

SessionFactory = sessionmaker[Session]


@dataclass
class ApplicationContainer:
    settings: Settings
    provider_settings: ProviderSettingsOperations
    connections: ConnectionOperations
    oauth: OAuthOperations
    workspaces: WorkspaceOperations
    sessions: sessionmaker[Session]
    engine: Engine | None
    identity: SessionOperations
    grants: GrantOperations
    grant_repository: GrantRepository
    conversations: ConversationOperations
    rag: ChatOperations
    ingestion: IngestionWorkflow
    outbox: OutboxRepository
    permissions: SourcePermissionRepository
    rag_store: SqlRagRepository
    admin: AdminOperations
    demo: DemoOperations

    def startup(self) -> None:
        if self.settings.mock_mode:
            self.ingestion.seed()
        self.rag_store.recover_running_requests()

    def close(self) -> None:
        if self.engine:
            self.engine.dispose()


def create_container(
    settings: Settings,
    sessions: sessionmaker[Session] | None = None,
    connector: SourceConnector | None = None,
    provider: GenerationProvider | None = None,
) -> ApplicationContainer:
    engine = None
    if sessions is None:
        engine, sessions = database(settings.database_url)
    identity_store = SqlIdentityRepository(sessions)
    grant_store = SqlGrantRepository(sessions)
    ingestion = IngestionOperations(
        SqlIngestionRepository(sessions),
        tuple(
            prepare_document(external_id, title, text, frozenset(readers))
            for external_id, title, text, readers in FIXTURES
        ),
    )
    permissions = SqlSourcePermissions(sessions)
    rag_store = SqlRagRepository(sessions)
    connection_store = SqlConnectionRepository(sessions, settings.encryption_key)
    oauth_client = VendorOAuthClient()
    tokens = TokenOperations(
        SqlCredentialRepository(sessions, settings.encryption_key),
        oauth_client,
        settings,
    )
    sources = {"google_drive": GoogleDriveSource(), "sharepoint": SharePointSource()}
    workspaces = WorkspaceOperations(
        SqlWorkspaceRepository(sessions), settings.public_origin
    )
    provider_store = SqlProviderSettingsRepository(sessions, settings.encryption_key)
    provider_settings = ProviderSettingsOperations(
        provider_store,
        {"openai": settings.openai_models, "anthropic": settings.anthropic_models},
    )
    rag = ChatOperations(
        AsyncRagRepository(rag_store),
        connector
        or DelegatedSourceConnector(
            connection_store, tokens, sources, MockSourceConnector(permissions)
        ),
        provider or ConfiguredGeneration(provider_store, DemoExtractiveProvider()),
    )
    conversation_store = SqlConversationRepository(sessions)
    identity = SessionOperations(identity_store, settings.session_hours)
    return ApplicationContainer(
        settings,
        provider_settings,
        ConnectionOperations(connection_store, tokens, sources, workspaces),
        OAuthOperations(
            SqlOAuthRepository(sessions, settings), settings, oauth_client, identity
        ),
        workspaces,
        sessions,
        engine,
        identity,
        GrantOperations(grant_store, ingestion),
        grant_store,
        ConversationOperations(
            conversation_store,
            rag.disclosure,
            AsyncHistoryRepository(conversation_store),
        ),
        rag,
        ingestion,
        SqlOutboxRepository(sessions),
        permissions,
        rag_store,
        AdminOperations(grant_store),
        DemoOperations(permissions),
    )


@contextmanager
def worker_container(settings: Settings) -> Iterator[ApplicationContainer]:
    container = create_container(settings)
    try:
        yield container
    finally:
        container.close()

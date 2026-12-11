"""FastAPI application lifecycle and router registration."""

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from asyncer import asyncify
from fastapi import FastAPI

from app.adapters.log_redaction import install_redaction
from app.composition import ApplicationContainer, SessionFactory, create_container
from app.config import Settings
from app.routers import (
    admin,
    auth_options,
    catalog,
    chat,
    citations,
    connections,
    conversations,
    demo,
    grants,
    health,
    oauth,
    providers,
    workspaces,
)
from app.routers import sessions as sessions_router
from app.routers.errors import register_errors
from app.routers.middleware import register_middleware


def create_app(
    settings: Settings | None = None,
    sessions: SessionFactory | None = None,
    container: ApplicationContainer | None = None,
) -> FastAPI:
    install_redaction()
    settings = settings or (container.settings if container else Settings())
    container = container or create_container(settings, sessions)

    @asynccontextmanager
    async def lifespan(app: FastAPI) -> AsyncIterator[None]:
        try:
            await asyncify(container.startup)()
            yield
        finally:
            await asyncify(container.close)()

    app = FastAPI(title="WeaveRAG", version="0.1.0", lifespan=lifespan)
    app.state.container = container
    # Explicit compatibility references for existing tooling and regression fixtures.
    app.state.settings, app.state.sessions, app.state.rag = (
        settings,
        container.sessions,
        container.rag,
    )
    register_middleware(app, settings)
    register_errors(app)
    for module in (
        auth_options,
        health,
        sessions_router,
        catalog,
        grants,
        conversations,
        chat,
        citations,
        demo,
        admin,
        workspaces,
        oauth,
        connections,
        providers,
    ):
        app.include_router(module.router)
    return app


app = create_app()

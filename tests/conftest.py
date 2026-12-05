"""Shared fixtures: the FastAPI app on in-memory SQLite with auth bypassed."""

import httpx
import pytest
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine
from sqlalchemy.pool import StaticPool

from apps.backend.api.deps import get_current_active_user
from apps.backend.api.routes import chat as chat_routes
from apps.backend.core.database import Base, get_db
from apps.backend.main import app
from apps.backend.models import User
from apps.backend.services import ingestion


@pytest.fixture
async def client(monkeypatch):
    engine = create_async_engine(
        "sqlite+aiosqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    session_maker = async_sessionmaker(engine, expire_on_commit=False)

    async with session_maker() as session:
        user = User(email="learner@example.com", hashed_password="x", full_name="Learner")
        user.preferences = {"target_language": "Spanish"}
        session.add(user)
        await session.commit()

    async def override_get_db():
        async with session_maker() as session:
            yield session
            await session.commit()

    app.dependency_overrides[get_db] = override_get_db
    app.dependency_overrides[get_current_active_user] = lambda: user
    monkeypatch.setattr(chat_routes, "async_session_maker", session_maker)
    monkeypatch.setattr(ingestion, "async_session_maker", session_maker)

    transport = httpx.ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as http:
        http.session_maker = session_maker
        http.user = user
        yield http

    app.dependency_overrides.clear()
    await engine.dispose()

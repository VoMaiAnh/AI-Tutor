"""Smoke tests: the app imports, routes are registered, and the ORM schema builds."""

from fastapi.testclient import TestClient
from sqlalchemy import create_engine, inspect

from apps.backend.core.database import Base
from apps.backend.main import app


def test_health_endpoint() -> None:
    # No `with` block, so the lifespan (which needs PostgreSQL) does not run.
    client = TestClient(app)

    response = client.get("/health")

    assert response.status_code == 200
    assert response.json() == {"status": "healthy"}


def test_api_routes_are_registered() -> None:
    paths = set(app.openapi()["paths"])

    for expected in (
        "/api/v1/auth/login",
        "/api/v1/auth/register",
        "/api/v1/documents/upload",
        "/api/v1/chat/",
        "/api/v1/chat/conversations/{conversation_id}",
        "/api/v1/quiz/generate",
    ):
        assert expected in paths


def test_orm_schema_creates_all_tables() -> None:
    engine = create_engine("sqlite://")

    Base.metadata.create_all(engine)

    assert set(inspect(engine).get_table_names()) >= {
        "users",
        "documents",
        "document_chunks",
        "conversations",
        "messages",
    }


def test_protected_route_requires_token() -> None:
    client = TestClient(app)

    response = client.get("/api/v1/documents/")

    assert response.status_code in (401, 403)

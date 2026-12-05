import os
import subprocess
import sys
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from backend.app.config import Settings
from backend.app.database import build_engine
from backend.app.main import create_app


@pytest.fixture
def client(monkeypatch):
    monkeypatch.setenv("APP_ENV", "test")
    monkeypatch.delenv("DATABASE_URL", raising=False)
    with TestClient(create_app(), raise_server_exceptions=False) as instance:
        yield instance


def test_liveness_without_database(client):
    response = client.get("/api/health")
    assert response.status_code == 200
    assert response.json() == {"status": "ok", "database": "not_checked"}


def test_frontend_is_same_origin_and_has_security_headers(client):
    response = client.get("/")
    assert response.status_code == 200
    assert '<html lang="vi">' in response.text
    assert 'type="module"' in response.text
    assert response.headers["x-content-type-options"] == "nosniff"
    assert "script-src 'self'" in response.headers["content-security-policy"]


@pytest.mark.parametrize(
    "path",
    [
        "/css/dung_chung/khung_ung_dung.css",
        "/js/ung_dung.js",
        "/js/dung_chung/ket_noi/yeu_cau_api.js",
        "/assets/brand.svg",
    ],
)
def test_static_assets(client, path):
    response = client.get(path)
    assert response.status_code == 200
    assert "text/html" not in response.headers["content-type"]


@pytest.mark.parametrize(
    "path", ["/api/missing", "/.env", "/docs/srs.docx", "/js/%2e%2e/%2e%2e/.env"]
)
def test_unknown_or_private_files_not_served(client, path):
    response = client.get(path)
    assert response.status_code == 404
    assert response.json()["error"]["code"] == "HTTP_404"


def test_mutation_is_not_available(client):
    response = client.post("/api/health", json={"secret": "do-not-echo"})
    assert response.status_code == 405
    assert "do-not-echo" not in response.text


def test_internal_error_is_sanitized(monkeypatch):
    monkeypatch.setenv("APP_ENV", "test")
    app = create_app()

    @app.get("/api/test-error")
    def test_error():
        raise RuntimeError("sensitive-internal-detail")

    with TestClient(app, raise_server_exceptions=False) as client:
        response = client.get("/api/test-error")
    assert response.status_code == 500
    assert response.json()["error"]["code"] == "INTERNAL_ERROR"
    assert "sensitive-internal-detail" not in response.text


def test_production_disables_api_docs(monkeypatch):
    monkeypatch.setenv("APP_ENV", "production")
    with TestClient(create_app()) as client:
        assert client.get("/api/docs").status_code == 404
        assert client.get("/api/openapi.json").status_code == 404


def test_invalid_configuration_and_secret_repr(monkeypatch):
    monkeypatch.setenv("APP_ENV", "invalid")
    with pytest.raises(ValueError):
        Settings.from_env()
    assert "sensitive" not in repr(Settings(database_url="sensitive"))


def test_database_is_opt_in_and_enforces_sql_server():
    with pytest.raises(ValueError, match="not configured"):
        build_engine("")
    with pytest.raises(ValueError, match="SQL Server"):
        build_engine("sqlite://")


def test_development_migrations_are_blocked_in_production():
    root = Path(__file__).resolve().parents[2]
    result = subprocess.run(
        [sys.executable, "-m", "alembic", "-c", "backend/alembic.ini", "upgrade", "head"],
        cwd=root,
        env={**os.environ, "APP_ENV": "production"},
        capture_output=True,
        text=True,
        encoding="utf-8",
    )
    assert result.returncode != 0
    assert "authorized for development only" in result.stderr

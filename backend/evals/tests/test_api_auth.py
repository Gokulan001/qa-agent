import asyncio

import psycopg
import pytest
from fastapi.routing import APIRoute
from fastapi.testclient import TestClient

from app import main as main_module
from app import startup
from app.auth import PUBLIC_PATHS


@pytest.fixture
def client(monkeypatch):
    monkeypatch.setattr(main_module, "get_run", lambda run_id: None)
    return TestClient(main_module.app)  # no `with`: skips the real startup (databases, sweep)


def test_api_stays_open_when_no_key_is_configured(client, monkeypatch):
    monkeypatch.delenv("QA_API_KEY", raising=False)
    assert client.get("/runs/x").status_code == 404


def test_missing_or_wrong_key_is_refused(client, monkeypatch):
    monkeypatch.setenv("QA_API_KEY", "s3cret")
    assert client.get("/runs/x").status_code == 401
    assert client.get("/runs/x", headers={"X-API-Key": "wrong"}).status_code == 401
    assert client.get("/runs/x", headers={"X-API-Key": "s3cret!"}).status_code == 401


def test_correct_key_reaches_the_route(client, monkeypatch):
    monkeypatch.setenv("QA_API_KEY", "s3cret")
    assert client.get("/runs/x", headers={"X-API-Key": "s3cret"}).status_code == 404


def test_health_needs_no_key(client, monkeypatch):
    monkeypatch.setenv("QA_API_KEY", "s3cret")
    assert client.get("/health").status_code == 200


def test_health_reports_the_deployed_version(client, monkeypatch):
    """The deploy pipeline reads this to confirm the new image is the one running."""
    monkeypatch.setenv("GIT_SHA", "abc123")
    assert client.get("/health").json() == {"status": "ok", "version": "abc123"}


def test_every_route_except_health_is_protected(client, monkeypatch):
    """Fails if a route is ever added outside the app-wide key check."""
    monkeypatch.setenv("QA_API_KEY", "s3cret")
    routes = [r for r in main_module.app.routes if isinstance(r, APIRoute) and r.path not in PUBLIC_PATHS]
    assert routes
    for route in routes:
        path = route.path.replace("{run_id}", "x").replace("{artifact_id}", "y")
        for method in route.methods:
            assert client.request(method, path).status_code == 401, f"{method} {route.path} is not protected"


def test_cors_preflight_does_not_need_the_key(client, monkeypatch):
    monkeypatch.setenv("QA_API_KEY", "s3cret")
    response = client.options("/runs", headers={
        "Origin": "http://localhost:3001",
        "Access-Control-Request-Method": "GET",
        "Access-Control-Request-Headers": "x-api-key",
    })
    assert response.status_code == 200
    assert "x-api-key" in response.headers["access-control-allow-headers"].lower()


def test_cors_origins_default_to_the_local_dashboard(monkeypatch):
    monkeypatch.delenv("CORS_ORIGINS", raising=False)
    assert main_module.cors_origins() == ["http://localhost:3001", "http://127.0.0.1:3001"]


def test_cors_origins_come_from_the_environment(monkeypatch):
    monkeypatch.setenv("CORS_ORIGINS", "https://qa.example.com/, https://other.vercel.app")
    assert main_module.cors_origins() == ["https://qa.example.com", "https://other.vercel.app"]


def test_production_refuses_to_start_without_a_key(monkeypatch):
    monkeypatch.setenv("APP_ENV", "production")
    monkeypatch.delenv("QA_API_KEY", raising=False)
    monkeypatch.setattr(startup, "POSTGRES_URL", "postgresql://db")
    with pytest.raises(RuntimeError, match="QA_API_KEY"):
        startup.check_production_config()


def test_production_refuses_to_start_without_a_database(monkeypatch):
    monkeypatch.setenv("APP_ENV", "production")
    monkeypatch.setenv("QA_API_KEY", "s3cret")
    monkeypatch.setattr(startup, "POSTGRES_URL", None)
    with pytest.raises(RuntimeError, match="DATABASE_URL"):
        startup.check_production_config()


def test_production_starts_when_configured(monkeypatch):
    monkeypatch.setenv("APP_ENV", "production")
    monkeypatch.setenv("QA_API_KEY", "s3cret")
    monkeypatch.setattr(startup, "POSTGRES_URL", "postgresql://db")
    startup.check_production_config()


def test_local_start_without_a_key_only_warns(monkeypatch, capsys):
    monkeypatch.delenv("APP_ENV", raising=False)
    monkeypatch.delenv("QA_API_KEY", raising=False)
    startup.check_production_config()
    assert "QA_API_KEY is not set" in capsys.readouterr().out


class FakeConnection:
    def __init__(self, lock_free: bool):
        self.lock_free = lock_free
        self.closed = False

    async def execute(self, sql, params=None):
        return self

    async def fetchone(self):
        return (self.lock_free,)

    async def close(self):
        self.closed = True


def _use_fake_database(monkeypatch, connection):
    async def connect(*args, **kwargs):
        return connection

    monkeypatch.setattr(startup, "POSTGRES_URL", "postgresql://db")
    monkeypatch.setattr(psycopg.AsyncConnection, "connect", connect)


def test_second_backend_on_the_same_database_is_refused(monkeypatch):
    connection = FakeConnection(lock_free=False)
    _use_fake_database(monkeypatch, connection)
    monkeypatch.setattr(startup, "INSTANCE_LOCK_WAIT_SECONDS", 0)

    async def start():
        async with startup.single_instance_guard():
            pytest.fail("a second backend must not get past the guard")

    with pytest.raises(RuntimeError, match="already running"):
        asyncio.run(start())
    assert connection.closed


def test_first_backend_holds_the_lock_until_it_stops(monkeypatch):
    connection = FakeConnection(lock_free=True)
    _use_fake_database(monkeypatch, connection)

    async def run():
        async with startup.single_instance_guard():
            assert not connection.closed
        assert connection.closed

    asyncio.run(run())


def test_guard_does_nothing_with_local_sqlite(monkeypatch):
    monkeypatch.setattr(startup, "POSTGRES_URL", None)

    async def run():
        async with startup.single_instance_guard():
            pass

    asyncio.run(run())

from unittest.mock import Mock

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import sessionmaker

from backend.app.auth import router
from backend.app.database import session
from backend.app.main import app


@pytest.fixture(autouse=True)
def no_database(monkeypatch):
    # Если обработчик случайно дойдёт до SQL, у сессии не будет подключения.
    monkeypatch.setattr(session, "SessionLocal", sessionmaker())


@pytest.mark.parametrize("path, payload, field", [
    ("/auth/login", {"email": "user@example.org", "password": "x" * 101}, "password"),
    ("/auth/refresh", {"refresh_token": "x" * 257}, "refresh_token"),
    ("/users/create", {"email": "user@example.org", "password": "p@ss-7",
                       "name": "Анна", "second_name": "Тест"}, "password"),
])
def test_validation_error_does_not_echo_credentials(path, payload, field):
    with TestClient(app) as client:
        response = client.post(path, json=payload)

    assert response.status_code == 422
    error, = response.json()["detail"]
    assert error["loc"] == ["body", field]
    assert set(error) == {"loc", "type", "msg"}
    assert payload[field] not in response.text


def test_unexpected_error_hides_details_in_response_and_log(monkeypatch, caplog):
    caplog.set_level("WARNING", logger="httpx")
    failure = Mock(side_effect=RuntimeError("private database details"))
    monkeypatch.setattr(router, "login_user", failure)
    with TestClient(app, raise_server_exceptions=False) as client:
        response = client.post("/auth/login?debug=private-query", json={
            "email": "user@example.org", "password": "private-password",
        })

    failure.assert_called_once()
    assert response.status_code == 500
    assert response.json() == {"detail": "Internal server error"}
    assert "RuntimeError" in caplog.text
    assert "private database details" not in caplog.text
    assert "private-query" not in caplog.text
    assert "private-password" not in caplog.text


@pytest.mark.parametrize("origin, status", [
    ("http://localhost:5173", 200),
    ("http://127.0.0.1:5173", 200),
    ("https://unrelated.example", 400),
])
def test_cors_for_frontend_requests(origin, status):
    with TestClient(app) as client:
        response = client.options("/users/read_me", headers={
            "Origin": origin,
            "Access-Control-Request-Method": "PATCH",
            "Access-Control-Request-Headers": "Authorization, Content-Type",
        })

    assert response.status_code == status
    assert response.headers.get("access-control-allow-origin") == (origin if status == 200 else None)

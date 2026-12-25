from datetime import datetime, timedelta, timezone
from hashlib import sha256
from types import SimpleNamespace
from unittest.mock import Mock

import jwt
import pytest

from backend.app.auth import security, service
from backend.app.auth.errors import InvalidAccessTokenError, InvalidCredentialsError, InvalidRefreshTokenError
from backend.app.auth.schemas import LoginRequest


def test_login_binds_tokens_to_one_session_with_configured_lifetimes(monkeypatch):
    monkeypatch.setattr(service.settings, "auth_secret_key", "unit-test-key-" * 3)
    monkeypatch.setattr(service.settings, "access_token_minutes", 7)
    monkeypatch.setattr(service.settings, "refresh_token_days", 3)
    session = Mock()
    data = LoginRequest(email="user@example.org", password="test-password")
    user = SimpleNamespace(id=9, password_hash=security.hash_password(data.password))
    lookup = Mock(return_value=user)
    save = Mock(return_value=SimpleNamespace(id=42))
    monkeypatch.setattr(service, "get_user_by_email", lookup)
    monkeypatch.setattr(service, "add_auth_session", save)

    tokens = service.login_user(session, data)

    lookup.assert_called_once_with(session, data.email, lock=True)
    save.assert_called_once_with(
        session=session, user_id=9, token_hash=sha256(tokens.refresh_token.encode()).hexdigest(),
        expires_at=user.last_login_at + timedelta(days=3),
    )
    assert security.get_session_from_access_token(tokens.access_token) == (9, 42)
    claims = jwt.decode(tokens.access_token, service.settings.auth_secret_key, algorithms=["HS256"])
    assert claims["exp"] - claims["iat"] == 7 * 60
    session.commit.assert_called_once()


@pytest.mark.parametrize("changes", [
    {"type": "refresh"}, {"sub": "0"}, {"sid": -1}, {"sub": "invalid"}, {"sid": None},
    {"exp": 1},
])
def test_signed_token_with_invalid_claims_is_rejected(monkeypatch, changes):
    key = "unit-test-key-" * 3
    monkeypatch.setattr(security.settings, "auth_secret_key", key)
    expires = datetime.now(timezone.utc) + timedelta(minutes=5)
    claims = {"sub": "7", "sid": 3, "type": "access", "exp": expires, **changes}
    token = jwt.encode(claims, key, algorithm="HS256")

    with pytest.raises(InvalidAccessTokenError):
        security.get_session_from_access_token(token)


def test_unknown_email_does_not_start_a_session(monkeypatch):
    session = Mock()
    monkeypatch.setattr(service, "get_user_by_email", Mock(return_value=None))
    data = LoginRequest(email="missing@example.org", password="test-password")

    with pytest.raises(InvalidCredentialsError):
        service.login_user(session, data)

    session.add.assert_not_called()
    session.commit.assert_not_called()


@pytest.mark.parametrize("consumed_user_id", [None, 8])
def test_refresh_requires_same_user_after_lock(monkeypatch, consumed_user_id):
    session = Mock()
    monkeypatch.setattr(service, "lock_refresh_user", Mock(return_value=SimpleNamespace(id=7)))
    monkeypatch.setattr(service, "consume_auth_session", Mock(return_value=consumed_user_id))
    issue = Mock()
    monkeypatch.setattr(service, "create_token_pair", issue)

    with pytest.raises(InvalidRefreshTokenError):
        service.refresh_tokens(session, "old-token")

    issue.assert_not_called()
    session.commit.assert_not_called()

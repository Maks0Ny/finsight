from types import SimpleNamespace
from unittest.mock import Mock

import pytest
from sqlalchemy.exc import IntegrityError

from backend.app.users import service
from backend.app.users.errors import UserAlreadyExistsError
from backend.app.users.schemas import PasswordChangeRequest, UserCreateRequest


@pytest.mark.parametrize("existing_user, error", [(object(), UserAlreadyExistsError), (None, IntegrityError)])
def test_registration_rechecks_email_after_rollback(monkeypatch, existing_user, error):
    session = Mock()
    # Между первой проверкой и сохранением тот же email могли занять.
    session.scalar.side_effect = [None, existing_user]
    session.commit.side_effect = IntegrityError("INSERT", {}, Exception())
    monkeypatch.setattr(service, "hash_password", Mock(return_value="password-hash"))
    data = UserCreateRequest(
        email="Test@Example.org", password="test-password", name="Иван", second_name="Тест",
    )

    with pytest.raises(error):
        service.register_user(session, data)

    session.rollback.assert_called_once()
    user = session.add.call_args.args[0]
    assert user.email == "test@example.org"
    assert user.password_hash == "password-hash"


def test_password_change_locks_user_and_revokes_sessions_at_update_time(monkeypatch):
    session = Mock()
    user = SimpleNamespace(id=7, password_hash="old-hash")
    data = PasswordChangeRequest(current_password="old-password", new_password="new-password")
    verify = Mock(return_value=True)
    hash_password = Mock(return_value="new-hash")
    revoke = Mock()
    monkeypatch.setattr(service, "verify_password", verify)
    monkeypatch.setattr(service, "hash_password", hash_password)
    monkeypatch.setattr(service, "revoke_all_sessions", revoke)

    service.change_password(session, user, data)

    session.refresh.assert_called_once_with(user, with_for_update=True)
    verify.assert_called_once_with(data.current_password, "old-hash")
    hash_password.assert_called_once_with(data.new_password)
    assert user.password_hash == "new-hash"
    revoke.assert_called_once_with(session, user.id, user.updated_at)
    session.commit.assert_called_once()

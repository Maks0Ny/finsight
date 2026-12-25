from datetime import datetime, timezone

from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from ..auth.repository import revoke_all_sessions
from ..auth.security import hash_password, verify_password
from .errors import InvalidPasswordChange, UserAlreadyExistsError, UserNotFoundError
from .models import User
from .repository import get_user_by_id, get_user_by_email, save_user
from .schemas import PasswordChangeRequest, UserCreateRequest, UserProfileUpdateRequest


def get_user(session: Session, user_id: int) -> User:
    user = get_user_by_id(session, user_id)
    if user is None:
        raise UserNotFoundError()
    return user


def register_user(session: Session, data: UserCreateRequest) -> User:
    if get_user_by_email(session, data.email) is not None:
        raise UserAlreadyExistsError()
    now = datetime.now(timezone.utc)
    user = User(
        email=data.email.lower(), password_hash=hash_password(data.password),
        name=data.name, second_name=data.second_name, middle_name=data.middle_name,
        created_at=now, updated_at=now, last_login_at=None,
    )
    try:
        return save_user(session, user)
    except IntegrityError as exc:
        session.rollback()
        if get_user_by_email(session, data.email):
            raise UserAlreadyExistsError() from exc
        raise


def update_profile(session: Session, user: User, data: UserProfileUpdateRequest) -> User:
    for field, value in data.model_dump(exclude_unset=True).items():
        setattr(user, field, value)
    user.updated_at = datetime.now(timezone.utc)
    session.commit()
    return user


def change_password(session: Session, user: User, data: PasswordChangeRequest):
    session.refresh(user, with_for_update=True)
    if data.current_password == data.new_password or not verify_password(data.current_password, user.password_hash):
        raise InvalidPasswordChange()
    user.password_hash = hash_password(data.new_password)
    user.updated_at = datetime.now(timezone.utc)
    revoke_all_sessions(session, user.id, user.updated_at)
    session.commit()

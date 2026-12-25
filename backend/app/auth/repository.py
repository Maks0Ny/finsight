from datetime import datetime

from sqlalchemy import func, select, update
from sqlalchemy.orm import Session
from ..users.models import User

from .models import AuthSession



def add_auth_session(
    session: Session,
    user_id: int,
    token_hash: str,
    expires_at: datetime
) -> AuthSession:
    auth_session = AuthSession(
        user_id=user_id,
        token_hash=token_hash,
        expires_at=expires_at,
    )
    
    session.add(auth_session)
    session.flush()
    return auth_session
    
    
    
def lock_refresh_user(session: Session, token_hash: str, now: datetime):
    # Смена пароля и обновление токенов блокируют сначала пользователя,
    # затем сессии. Параллельное обновление не обойдёт отзыв всех сессий.
    statement = select(User).join(AuthSession, AuthSession.user_id == User.id).where(
        AuthSession.token_hash == token_hash,
        AuthSession.revoked_at.is_(None),
        AuthSession.expires_at > now,
    ).with_for_update(of=User)
    return session.scalar(statement)


def consume_auth_session(
    session: Session,
    token_hash: str,
    now: datetime
) -> int | None:
    statement = (
        update(AuthSession)
        .where(
            AuthSession.token_hash == token_hash,
            AuthSession.revoked_at.is_(None),
            AuthSession.expires_at > now,
        )
        .values(revoked_at=now)
        .returning(AuthSession.user_id)
    )
    
    return session.scalar(statement)


def get_session_user(session: Session, user_id: int, session_id: int) -> User | None:
    # Выход и смена пароля прекращают доступ сразу, даже пока JWT не истёк.
    statement = select(User).join(AuthSession, User.id == AuthSession.user_id).where(
        User.id == user_id,
        AuthSession.id == session_id,
        AuthSession.revoked_at.is_(None),
        AuthSession.expires_at > func.now(),
    )
    return session.scalar(statement)


def revoke_all_sessions(session: Session, user_id: int, now: datetime):
    session.execute(update(AuthSession).where(
        AuthSession.user_id == user_id, AuthSession.revoked_at.is_(None),
    ).values(revoked_at=now))

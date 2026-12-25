from datetime import datetime, timezone, timedelta
from sqlalchemy.orm import Session

from ..core.config import settings
from .schemas import LoginRequest, TokenResponse
from .errors import InvalidCredentialsError, InvalidRefreshTokenError
from .security import verify_password, create_access_token, create_refresh_token, hash_refresh_token

from ..users.repository import get_user_by_email
from .repository import add_auth_session, consume_auth_session, lock_refresh_user


def create_token_pair(
    session: Session,
    user_id: int,
    now: datetime,
) -> TokenResponse:
    refresh_token = create_refresh_token()
    
    auth_session = add_auth_session(
        session=session,
        user_id=user_id,
        token_hash=hash_refresh_token(refresh_token),
        expires_at=now + timedelta(days=settings.refresh_token_days)
    )
    
    return TokenResponse(
        access_token=create_access_token(user_id, auth_session.id),
        refresh_token=refresh_token,
    )

def refresh_tokens(
    session: Session,
    old_refresh_token: str,
) -> TokenResponse:
    
    now_time = datetime.now(timezone.utc)
    
    token_hash = hash_refresh_token(old_refresh_token)
    user = lock_refresh_user(session, token_hash, now_time)
    if user is None or consume_auth_session(session, token_hash, now_time) != user.id:
        raise InvalidRefreshTokenError()

    tokens = create_token_pair(session, user.id, now_time)
    session.commit()

    return tokens


def login_user(
    session: Session,
    data: LoginRequest
) -> TokenResponse:
    
    user = get_user_by_email(session, data.email, lock=True)
    
    if user is None or not verify_password(data.password, user.password_hash):
        raise InvalidCredentialsError()
    
    now = datetime.now(timezone.utc)
    user.last_login_at = now
    
    tokens = create_token_pair(session, user.id, now)
    session.commit()

    return tokens


def logout_user(
    session: Session,
    refresh_token: str,
) -> None:
    
    now = datetime.now(timezone.utc)
    token_hash = hash_refresh_token(refresh_token)
    
    user_id = consume_auth_session(session, token_hash, now)
    
    if user_id is None:
        raise InvalidRefreshTokenError
    
    session.commit()

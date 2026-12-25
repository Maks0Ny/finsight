from sqlalchemy.orm import Session
from sqlalchemy import func, select
from .models import User


def get_user_by_id(
    session: Session, 
    user_id: int
) -> User | None:
    return session.get(User, user_id)


def get_user_by_email(
    session: Session,
    email: str,
    lock: bool = False,
) -> User | None:
    # При наличии старых записей с разным регистром предпочитаем точное совпадение.
    statement = (select(User).where(func.lower(User.email) == email.lower())
                 .order_by((User.email == email).desc(), User.id).limit(1))
    return session.scalar(statement.with_for_update() if lock else statement)


def save_user(
    session: Session, 
    user: User
) -> User:
    session.add(user)
    session.commit()
    session.refresh(user)
    
    return user

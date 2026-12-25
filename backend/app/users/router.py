from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from ..database.session import get_session
from .models import User
from .schemas import PasswordChangeRequest, UserResponse, UserCreateRequest, UserProfileUpdateRequest
from .errors import UserNotFoundError
from .service import change_password, register_user, update_profile

from ..auth.dependencies import get_current_user

router = APIRouter(prefix="/users", tags=["Users"])

@router.get("/read_me", response_model=UserResponse, status_code=200)
def read_me(
    user: User = Depends(get_current_user)
) -> User:
    return user

@router.patch("/read_me", response_model=UserResponse)
def edit_profile(
    data: UserProfileUpdateRequest,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_session),
):
    return update_profile(db, user, data)


@router.post("/change-password", status_code=204)
def edit_password(
    data: PasswordChangeRequest,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_session),
) -> None:
    change_password(db, user, data)


@router.get("/{user_id}", response_model=UserResponse, status_code=200)
def read_user(
    user_id: int,
    user: User = Depends(get_current_user),
) -> User:
    # ID передают владельцу для добавления в команду. Знание ID не даёт
    # доступа к чужой электронной почте и полному профилю.
    if user.id != user_id:
        raise UserNotFoundError()
    return user

@router.post("/create", response_model=UserResponse, status_code=201)
def create_user(
    data: UserCreateRequest,
    db: Session = Depends(get_session)
) -> User:
    return register_user(db, data)



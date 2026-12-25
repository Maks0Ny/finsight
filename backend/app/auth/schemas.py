from typing import Literal
from pydantic import BaseModel, EmailStr, Field


class LoginRequest(BaseModel):
    email: EmailStr
    password: str = Field(min_length=1, max_length=100)


class TokenResponse(BaseModel):
    access_token: str
    refresh_token: str
    token_type: Literal["bearer"] = "bearer" # Не принимаем ничего кроме bearer и подставляем bearer в любом случае
    # Bearer - это способ передачи токена в HTTP-заголовке
    
    
class RefreshRequest(BaseModel):
    refresh_token: str = Field(min_length=1, max_length=256)

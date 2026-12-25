from typing import Annotated

from pydantic import BaseModel, ConfigDict, EmailStr, Field, StringConstraints, model_validator


Name = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=50)]


class UserCreateRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    email: EmailStr = Field(max_length=100)
    password: str = Field(min_length=8, max_length=100)
    name: Name
    second_name: Name
    middle_name: Name | None = None


class UserProfileUpdateRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    name: Name | None = None
    second_name: Name | None = None
    middle_name: Name | None = None

    @model_validator(mode="after")
    def check_names(self):
        if not self.model_fields_set:
            raise ValueError("Нет полей для обновления")
        for field in ("name", "second_name"):
            if field in self.model_fields_set and getattr(self, field) is None:
                raise ValueError("Имя и фамилия обязательны")
        return self


class PasswordChangeRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    current_password: str = Field(min_length=1, max_length=100)
    new_password: str = Field(min_length=8, max_length=100)


class UserResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    email: EmailStr
    name: str
    second_name: str
    middle_name: str | None

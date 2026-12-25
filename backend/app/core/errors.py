from pydantic import BaseModel, Field


class AppError(Exception):
    status_code = 500
    detail = "Error"


class ErrorResponse(BaseModel):
    detail: str = Field(examples=["Dataset not found"])

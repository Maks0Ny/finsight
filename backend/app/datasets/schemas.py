from pydantic import BaseModel, ConfigDict
from datetime import datetime

class DatasetResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    organization_id: int
    uploaded_by_user_id: int

    name: str
    original_filename: str
    file_size_bytes: int
    format: str
    adapter_name: str | None = None
    attempt_number: int = 0
    archived_at: datetime | None = None
    started_at: datetime | None = None

    status: str
    total_rows: int
    valid_rows: int
    invalid_rows: int
    imported_rows: int
    error_message: str | None = None

    created_at: datetime
    updated_at: datetime
    completed_at: datetime | None


class ArchiveRequest(BaseModel):
    archived: bool

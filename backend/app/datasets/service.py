from datetime import datetime, timezone

from sqlalchemy.orm import Session
from fastapi import UploadFile

import hashlib
from uuid import uuid4

from ..core.config import settings

from ..organizations.errors import (
    OrganizationForbiddenError,
    OrganizationNotFoundError,
)
from ..organizations.repository import check_role, get_organization_by_id, record_event

from .errors import DatasetBusyError, DatasetFileTooLargeError, InvalidDatasetFileError, DatasetNotFoundError
from ..organizations.service import require_owner
from ..processing import repository as processing_repository
from .models import Dataset
from .repository import (
    save_dataset,
    get_datasets_by_organization_id,
    get_dataset_by_dataset_id,
)

CHUNK_SIZE = 1024 * 1024          # читаем по 1 МБ
MAX_FILE_SIZE = settings.max_csv_mb * 1024 * 1024
RAW_DIRECTORY = settings.raw_directory


def require_dataset_access(
    session: Session,
    organization_id: int,
    user_id: int,
    *,
    write: bool = False,
):
    organization = get_organization_by_id(session, organization_id)
    if organization is None:
        raise OrganizationNotFoundError()

    roles = {"owner", "analyst"} if write else {"owner", "analyst", "viewer"}
    if organization.status != "active" or check_role(session, user_id, organization_id) not in roles:
        raise OrganizationForbiddenError()
    return organization


def download_dataset(
    session: Session,
    organization_id: int,
    user_id: int,
    name: str,
    file: UploadFile,
) -> Dataset:

    require_dataset_access(session, organization_id, user_id, write=True)

    dataset_name = name.strip()
    original_filename = (file.filename or "").replace("\\", "/").split("/")[-1]
    file_format = original_filename.rpartition(".")[2].lower()

    if (
        not dataset_name
        or len(dataset_name) > 200
        or "." not in original_filename or file_format not in {"csv", "xml"}
        or "\x00" in original_filename or "\x00" in dataset_name
        or len(original_filename) > 255
    ):
        raise InvalidDatasetFileError()

    storage_key = f"{organization_id}/{uuid4().hex}.{file_format}"
    path = RAW_DIRECTORY / storage_key
    file_size = 0
    digest = hashlib.sha256()

    try:
        path.parent.mkdir(parents=True, exist_ok=True)

        with path.open("xb") as output:
            while chunk := file.file.read(CHUNK_SIZE):
                file_size += len(chunk)

                if file_size > MAX_FILE_SIZE:
                    raise DatasetFileTooLargeError()

                output.write(chunk)
                digest.update(chunk)

        if file_size == 0:
            raise InvalidDatasetFileError()

        dataset = Dataset(
            organization_id=organization_id,
            uploaded_by_user_id=user_id,
            name=dataset_name,
            original_filename=original_filename,
            storage_key=storage_key,
            file_sha256=digest.hexdigest(),
            file_size_bytes=file_size,
            source_type=f"{file_format}_upload",
            format=file_format,
            status="uploaded",
        )

        save_dataset(session, dataset)
        session.flush()
        session.refresh(dataset)
        record_event(session, organization_id, user_id, "dataset.uploaded", dataset.id)
        session.commit()
        return dataset

    except Exception:
        session.rollback()
        path.unlink(missing_ok=True)
        raise


def datasets_list(
    session: Session,
    user_id: int,
    organization_id: int,
    archived: bool = False,
) -> list[Dataset]:
    if archived:
        require_owner(session, user_id, organization_id)
        return get_datasets_by_organization_id(session, organization_id, archived=True)
    require_dataset_access(session, organization_id, user_id)
    return get_datasets_by_organization_id(session, organization_id)


def archive_dataset(session: Session, user_id: int, organization_id: int, dataset_id: int, archived: bool):
    require_owner(session, user_id, organization_id)
    dataset = processing_repository.lock_dataset(session, organization_id, dataset_id)
    if not dataset:
        raise DatasetNotFoundError()
    if archived == (dataset.archived_at is not None):
        return dataset
    if archived and (dataset.status in {"uploaded", "validating", "importing"}
                     or processing_repository.has_active_tasks(session, dataset)):
        raise DatasetBusyError()
    dataset.updated_at = datetime.now(timezone.utc)
    dataset.archived_at = dataset.updated_at if archived else None
    action = "dataset.archived" if archived else "dataset.restored"
    record_event(session, organization_id, user_id, action, dataset.id)
    session.commit()
    return dataset


def dataset_get(
    session: Session,
    user_id: int,
    dataset_id: int,
    organization_id: int,
    *,
    write: bool = False,
) -> Dataset:
    require_dataset_access(session, organization_id, user_id, write=write)
    dataset = get_dataset_by_dataset_id(session, organization_id, dataset_id)

    if dataset is None or dataset.archived_at is not None:
        raise DatasetNotFoundError()

    return dataset

from fastapi import APIRouter, Depends, File, Form, UploadFile, status
from sqlalchemy.orm import Session

from ..auth.dependencies import get_current_user
from ..core.errors import ErrorResponse
from ..database.session import get_session
from ..users.models import User
from ..processing.service import process_dataset

from .models import Dataset
from .schemas import ArchiveRequest, DatasetResponse
from .service import (
    archive_dataset,
    download_dataset,
    datasets_list,
    dataset_get,
)

router = APIRouter(prefix="/organizations/{organization_id}/datasets", tags=["Datasets"])

@router.post(
    "/upload",
    status_code = status.HTTP_201_CREATED,
    response_model = DatasetResponse,
    summary="Загрузить CSV или XML и поставить импорт в очередь",
    description=(
        "Файл в UTF-8. Для CSV нужен заголовок amount, amt или «Сумма». "
        "Пример XML — `<transactions><transaction><amount>-12.50</amount>"
        "<currency>RUB</currency></transaction></transactions>`. "
        "В ответе 201 вернётся ID датасета. Статус ready означает готовность данных. "
        "Ошибки отдельных операций доступны через /issues."
    ),
    responses={413: {"model": ErrorResponse, "description": "Превышен лимит размера файла"}},
)
#Form(...) говорит: «возьми текстовое поле name из отправленной формы»
#File(...) говорит: «возьми файл из поля file»
#UploadFile - сам объект полученного файла, с которым работает код
#... - поле обязательно.
def upload_dataset(
    organization_id: int,
    file: UploadFile = File(..., json_schema_extra={"format": "binary"}),
    name: str = Form(...),
    db: Session = Depends(get_session),
    current_user: User = Depends(get_current_user),
) -> DatasetResponse:
    dataset = download_dataset(
        db, organization_id, current_user.id, name, file
    )
    processed = process_dataset(db, organization_id, dataset.id, current_user.id)
    return DatasetResponse.model_validate(processed)


@router.get(
    "/list/",
    status_code = status.HTTP_200_OK,
    response_model = list[DatasetResponse]
)
def list_datasets(
    organization_id: int,
    archived: bool = False,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_session),
) -> list[Dataset]:
    return datasets_list(db, current_user.id, organization_id, archived)


@router.patch("/{dataset_id}/archive", response_model=DatasetResponse)
def change_archive(
    organization_id: int,
    dataset_id: int,
    data: ArchiveRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_session),
):
    return archive_dataset(db, current_user.id, organization_id, dataset_id, data.archived)


@router.get(
    "/{dataset_id}",
    status_code = status.HTTP_200_OK,
    response_model = DatasetResponse
)
def get_dataset(
    dataset_id: int,
    organization_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_session),
) -> Dataset | None:
    return dataset_get(
        db, 
        current_user.id, 
        dataset_id, 
        organization_id
    )

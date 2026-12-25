from io import BytesIO
from types import SimpleNamespace
from unittest.mock import Mock

import pytest
from fastapi import UploadFile

from backend.app.datasets import service
from backend.app.datasets.errors import InvalidDatasetFileError
from backend.app.organizations.errors import OrganizationForbiddenError, OrganizationNotFoundError


def test_datasets_list_returns_organization_datasets_for_analyst(monkeypatch):
    # Подменяем внешние зависимости сервиса
    session = Mock()
    organization = SimpleNamespace(status="active")
    expected_datasets = [SimpleNamespace(id=1), SimpleNamespace(id=2)]

    get_organization = Mock(return_value=organization)
    get_role = Mock(return_value="analyst")
    get_datasets = Mock(return_value=expected_datasets, spec=service.get_datasets_by_organization_id)

    monkeypatch.setattr(service, "get_organization_by_id", get_organization)
    monkeypatch.setattr(service, "check_role", get_role)
    monkeypatch.setattr(
        service,
        "get_datasets_by_organization_id",
        get_datasets,
    )


    result = service.datasets_list(
        session=session,
        user_id=7,
        organization_id=42,
    )

    # Проверяем и результат, и взаимодействие с зависимостями
    assert result == expected_datasets
    get_organization.assert_called_once_with(session, 42)
    get_role.assert_called_once_with(session, 7, 42)
    get_datasets.assert_called_once_with(session, 42)


@pytest.mark.parametrize("organization, role, error", [
    (None, None, OrganizationNotFoundError),
    (SimpleNamespace(status="suspended"), "owner", OrganizationForbiddenError),
    (SimpleNamespace(status="active"), None, OrganizationForbiddenError),
])
def test_denied_access_stops_before_loading_datasets(monkeypatch, organization, role, error):
    monkeypatch.setattr(service, "get_organization_by_id", Mock(return_value=organization))
    monkeypatch.setattr(service, "check_role", Mock(return_value=role))
    load = Mock()
    monkeypatch.setattr(service, "get_datasets_by_organization_id", load)

    with pytest.raises(error):
        service.datasets_list(Mock(), user_id=7, organization_id=42)
    load.assert_not_called()


@pytest.mark.parametrize("name, filename", [
    ("  ", "data.csv"), ("a" * 201, "data.csv"), ("data", "csv"),
    ("data", "a" * 252 + ".xml"), ("data", "bad\x00.csv"), ("bad\x00", "data.csv"),
], ids=["blank-name", "long-name", "no-extension", "long-filename", "nul-in-file", "nul-in-name"])
def test_invalid_upload_names_are_rejected_before_writing(monkeypatch, tmp_path, name, filename):
    monkeypatch.setattr(service, "require_dataset_access", Mock())
    monkeypatch.setattr(service, "RAW_DIRECTORY", tmp_path)
    file = UploadFile(BytesIO(b"amount\n1\n"), filename=filename)

    with pytest.raises(InvalidDatasetFileError):
        service.download_dataset(Mock(), 42, 7, name, file)
    assert not list(tmp_path.iterdir())


def test_failed_commit_removes_only_the_new_upload(monkeypatch, tmp_path):
    monkeypatch.setattr(service, "require_dataset_access", Mock())
    monkeypatch.setattr(service, "RAW_DIRECTORY", tmp_path)
    previous = tmp_path / "42" / "previous.csv"
    previous.parent.mkdir()
    previous.write_bytes(b"amount\n1\n")
    session = Mock()
    session.commit.side_effect = RuntimeError("commit failed")
    file = UploadFile(BytesIO(b"amount\n2\n"), filename="previous.csv")

    with pytest.raises(RuntimeError, match="commit failed"):
        service.download_dataset(session, 42, 7, "New", file)

    session.rollback.assert_called_once()
    assert list(previous.parent.iterdir()) == [previous]
    assert previous.read_bytes() == b"amount\n1\n"

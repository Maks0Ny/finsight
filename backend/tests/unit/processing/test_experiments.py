from types import SimpleNamespace
from unittest.mock import Mock

import pytest

from backend.app.processing import experiments, reports, repository
from backend.app.processing.errors import AnalysisNotFoundError, InvalidDataError
from backend.app.processing.schemas import ExperimentRequest, PredictionFilters, ReportRequest


def test_archive_between_access_check_and_lock_prevents_new_jobs(monkeypatch):
    session = Mock()
    dataset = SimpleNamespace(id=3, organization_id=2)
    archived = SimpleNamespace(archived_at="2026-01-01")
    monkeypatch.setattr(repository, "lock_dataset", Mock(return_value=archived))
    monkeypatch.setattr(reports.service, "export_csv", Mock())

    with pytest.raises(AnalysisNotFoundError):
        experiments.run_experiment(session, dataset, 7, ExperimentRequest())
    with pytest.raises(AnalysisNotFoundError):
        reports.request_report(session, dataset, 7, ReportRequest(report_type="transactions"))

    session.add.assert_not_called()
    session.commit.assert_not_called()


def test_legacy_experiment_without_saved_predictions_requires_retraining(monkeypatch):
    legacy = SimpleNamespace(status="succeeded", prediction_rows=0)
    monkeypatch.setattr(repository, "get_experiment", Mock(return_value=legacy))

    with pytest.raises(InvalidDataError, match="заново"):
        experiments.checked_predictions(Mock(), Mock(), 1, PredictionFilters())

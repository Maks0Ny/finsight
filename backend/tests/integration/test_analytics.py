import csv
from io import StringIO

import pytest
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError

from backend.app.database.session import get_session
from backend.app.main import app
from backend.app.processing import experiments, repository
from backend.app.processing.models import Experiment, Prediction
from backend.tests.integration.helpers import new_organization, new_user, upload


def test_profile_amount_filters_and_scoped_details(client):
    _, owner = new_user(client, "analyst")
    org = new_organization(client, owner, "reporting")
    data = b"transaction_date,amount,currency,id,source_label\n2025-01-01,10,RUB,x,1\n" \
           b",100,RUB,x,0\n,-1000,RUB,,\n,10000,RUB,,1\n,100,USD,y,\n"
    dataset = upload(client, org, owner, data)
    assert dataset["adapter_name"] == "currency_transactions"
    base = org + f"/datasets/{dataset['id']}"
    profile = client.get(base + "/profile", headers=owner).json()
    assert len(profile) == 2 and profile[0]["currency"] == "RUB"
    assert [profile[0][key] for key in ("rows", "labeled", "positives", "repeated_ids", "dated")] == [4, 3, 2, 1, 1]
    assert [profile[0][key] for key in ("under_100", "under_1000", "under_10000", "over_10000")] == [1, 1, 1, 1]
    path = base + "/transactions"
    page = client.get(path + "?amount_min=-1000&amount_max=10&sort=amount_asc", headers=owner).json()
    assert [row["source_row_number"] for row in page["items"]] == [4, 2]
    first = page["items"][0]
    assert client.get(path + f"/{first['id']}", headers=owner).json() == first
    assert client.get(path + "/987", headers=owner).status_code == 404
    for query in ["amount_min=2&amount_max=1", "sort=unknown", "amount_min=nan", "amount_min=1.00001"]:
        assert client.get(path + "?" + query, headers=owner).status_code == 422
    other = upload(client, org, owner, b"amt,trans_num,trans_date_trans_time,is_fraud\n1,tx1,2025-01-01,0\n")
    assert other["adapter_name"] == "fraud_transactions"
    assert client.get(org + f"/datasets/{other['id']}/transactions/{first['id']}", headers=owner).status_code == 404


@pytest.mark.parametrize("kind", ["linear_regression", "logistic_regression", "decision_tree"])
def test_train_predict_apply_and_export(client, kind, monkeypatch):
    _, owner = new_user(client, "owner")
    org = new_organization(client, owner, "company")
    train = upload(client, org, owner, b"amount,category,is_fraud\n" + b"1,A,0\n99,B,1\n" * 20 + b"3,C,\n")
    target = upload(client, org, owner, b"amount,category,is_fraud\n1,A,0\n99,B,1\n4,A,\n")
    base = org + f"/datasets/{train['id']}"
    other = org + f"/datasets/{target['id']}"
    config = {"model_type": kind, "auto_threshold": True, "regularization": "l1", "strength": 0.001}
    item = client.post(base + "/experiments", headers=owner, json=config).json()
    assert item["status"] == "succeeded" and item["prediction_rows"] == 41
    assert item["feature_names"] and "parameters" not in item
    path = base + f"/experiments/{item['id']}"
    assert client.get(path, headers=owner).json()["metrics"] == item["metrics"]
    assert client.get(other + f"/experiments/{item['id']}", headers=owner).status_code == 404
    predictions = path + "/predictions"
    first = client.get(predictions + "?page_size=1", headers=owner).json()
    assert first["total"] == 41 and len(first["items"]) == 1
    assert first["flagged"] == item["metrics"].get("flagged")
    page = client.get(predictions + "?page_size=2&sample=test", headers=owner).json()
    assert page["total"] == item["test_rows"] and len(page["items"]) == 2
    assert page["items"][0]["explanation"]
    if kind == "linear_regression":
        assert page["flagged"] is None
        assert client.get(predictions + "?min_risk=0", headers=owner).status_code == 422
        assert page["items"][0]["predicted_amount"] is not None
        filters = {"sample": "test"}
    else:
        assert item["metrics"]["f1"] == 1.0 and item["metrics"]["roc_auc"] == 1.0
        filters = {"predicted_label": 1, "min_risk": 0.5}
        selected = client.get(predictions, headers=owner, params=filters).json()
        assert selected["total"] == selected["flagged"] == 20
        assert all(row["predicted_label"] == 1 for row in selected["items"])
        assert client.get(predictions + "?predicted_label=0", headers=owner).json()["total"] == 21

    # Для другого файла запрещаем повторное обучение даже в тесте.
    def no_training(*args):
        pytest.fail("Повторное обучение при применении готовой модели")

    monkeypatch.setattr(repository, "training_rows", no_training)
    applied = client.post(path + "/apply", headers=owner, json={"dataset_id": target["id"]}).json()
    assert applied["status"] == "succeeded" and applied["prediction_rows"] == 3
    assert applied["train_rows"] == item["train_rows"]
    assert applied["hyperparameters"]["source_experiment_id"] == item["id"]
    assert applied["decision_threshold"] == item["decision_threshold"]
    repeat = other + f"/experiments/{applied['id']}/apply"
    assert client.post(repeat, headers=owner, json={"dataset_id": train["id"]}).status_code == 422
    if kind == "linear_regression":
        assert applied["test_rows"] == 3 and applied["metrics"]["mae"] > 0
    else:
        assert applied["test_rows"] == 2 and applied["metrics"]["f1"] == 1.0
    assert client.post(path + "/apply", headers=owner, json={"dataset_id": train["id"]}).status_code == 422

    report_data = {"report_type": "predictions", "experiment_id": item["id"], "prediction_filters": filters}
    report = client.post(base + "/reports", headers=owner, json=report_data).json()
    assert report["status"] == "succeeded"
    file = client.get(base + f"/reports/{report['id']}/download", headers=owner)
    rows = list(csv.reader(StringIO(file.content.decode("utf-8-sig")), delimiter=";"))
    assert len(rows) == 1 + (item["test_rows"] if kind == "linear_regression" else 20)
    assert "Прогноз класса" in rows[0]

    for session in app.dependency_overrides[get_session]():
        assert session.scalar(select(func.count()).select_from(Prediction)) == 44
        first = session.get(Experiment, item["id"])
        second = session.get(Experiment, applied["id"])
        assert first.parameters == second.parameters
        # Подменить dataset_id у прогноза не позволит составной внешний ключ.
        with pytest.raises(IntegrityError), session.begin_nested():
            session.add(Prediction(
                experiment_id=first.id, dataset_id=target["id"], organization_id=first.organization_id,
                source_row_number=2, sample="test", probability=0.1,
            ))
            session.flush()


def test_reports_filter_files_and_recheck_permissions(client, tmp_path):
    _, owner = new_user(client, "owner")
    member_id, member = new_user(client, "analyst")
    org = new_organization(client, owner, "company")
    client.post(org + "/members", headers=owner, json={"user_id": member_id, "role": "analyst"})
    dataset = upload(client, org, owner, b"amount,category,description\n1,A,ok\n2,B,=SUM(1)\n3,B,third\n")
    base = org + f"/datasets/{dataset['id']}"
    reports = base + "/reports"
    for kind in ("transactions", "categories"):
        job = client.post(reports, headers=member, json={
            "report_type": kind, "filters": {"amount_min": "2", "category": "B"},
        }).json()
        path = reports + f"/{job['id']}"
        assert client.get(path, headers=member).json()["status"] == "succeeded"
        output = client.get(path + "/download", headers=member)
        assert len(output.content) == job["file_size_bytes"]
        if kind == "transactions":
            assert len(output.text.splitlines()) == 3 and "'=SUM(1)" in output.text
        else:
            assert len(output.text.splitlines()) == 2 and "B;2;" in output.text
    assert len(client.get(reports, headers=member).json()) == 2
    assert client.post(reports, headers=member, json={"report_type": "predictions"}).status_code == 422
    assert client.get(reports + "/999", headers=member).status_code == 404
    assert client.patch(org + f"/members/{member_id}", headers=owner, json={"role": "viewer"}).status_code == 204
    assert client.get(path + "/download", headers=member).status_code == 403
    for file in (tmp_path / "reports").rglob("*.csv"):
        file.unlink()
    assert client.get(path + "/download", headers=owner).status_code == 404

def test_small_training_limit_keeps_rare_class_and_all_predictions(client, monkeypatch):
    # Понижаем лимит в тесте, чтобы проверить тот же SQL, что на большом файле.
    monkeypatch.setattr(experiments, "MAX_TRAINING_ROWS", 10)
    _, owner = new_user(client, "sample")
    org = new_organization(client, owner, "company")
    raw = b"amount,is_fraud\n" + b"1,0\n" * 50 + b"100,1\n90,1\n45,\n"
    dataset = upload(client, org, owner, raw)
    base = org + f"/datasets/{dataset['id']}/experiments"
    options = client.get(base + "/options", headers=owner).json()
    assert options == [{"currency": None, "rows": 53, "labeled": 52, "positives": 2}]
    selections = []
    for _ in range(2):
        result = client.post(base, headers=owner, json={"model_type": "decision_tree", "seed": 12}).json()
        assert result["train_rows"] + result["test_rows"] == 10
        assert result["prediction_rows"] == 53 and result["metrics"]["train_positives"] == 1
        path = base + f"/{result['id']}/predictions"
        page = client.get(path + "?sample=test", headers=owner).json()
        assert sum(row["transaction"]["source_label"] for row in page["items"]) == 1
        selections.append([row["transaction"]["source_row_number"] for row in page["items"]])
        assert client.get(path + "?sample=inference", headers=owner).json()["total"] == 43
    assert selections[0] == selections[1]


def test_model_cannot_be_applied_to_another_currency(client):
    _, owner = new_user(client, "currencies")
    org = new_organization(client, owner, "currencies")
    train = upload(client, org, owner, b"amount,category,currency\n" + b"1,A,RUB\n2,B,RUB\n" * 5)
    other = upload(client, org, owner, b"amount,currency\n5,EUR\n")
    path = org + f"/datasets/{train['id']}/experiments"
    model = client.post(path, headers=owner, json={"currency": "RUB"}).json()
    assert model["status"] == "succeeded"

    response = client.post(path + f"/{model['id']}/apply", headers=owner, json={"dataset_id": other["id"]})

    assert response.status_code == 422 and "валюте модели" in response.json()["detail"]
    assert client.get(org + f"/datasets/{other['id']}/experiments", headers=owner).json() == []

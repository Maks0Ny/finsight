"""Сквозная проверка в отдельной среде с реальными API, PostgreSQL, Redis и воркером."""

import os
import time
from decimal import Decimal, ROUND_HALF_UP
from pathlib import Path
from urllib.parse import urlparse
from uuid import uuid4

import httpx
import pytest


def wait_for_result(client, path, *, expected=("succeeded", "ready")):
    deadline = time.monotonic() + 60
    while time.monotonic() < deadline:
        data = client.get(path).raise_for_status().json()
        if data["status"] in expected:
            return data
        assert data["status"] not in {"failed", "invalid", "ready", "succeeded"}, data
        time.sleep(0.2)
    pytest.fail(f"Воркер не завершил задачу {path}")


@pytest.fixture
def workspace():
    url = os.getenv("FINSIGHT_E2E_URL")
    if not url:
        pytest.skip("Укажите FINSIGHT_E2E_URL отдельного тестового API")
    assert urlparse(url).port != 8000, "Используйте тестовый API отдельно от рабочей базы"
    key = uuid4().hex[:12]
    credentials = {"email": f"test-{key}@example.org", "password": uuid4().hex}

    with httpx.Client(base_url=url, timeout=30) as client:
        health = client.get("/health/worker").raise_for_status().json()
        assert health["enabled"] and health["redis"]
        client.post("/users/create", json={
            **credentials, "name": "Анна", "second_name": "Тестова",
        }).raise_for_status()
        tokens = client.post("/auth/login", json=credentials).raise_for_status().json()
        client.headers["Authorization"] = "Bearer " + tokens["access_token"]
        org = client.post("/organizations/create", json={
            "name": "Пример", "slug": f"company-{key}",
        }).raise_for_status().json()
        datasets = f"/organizations/{org['id']}/datasets"
        try:
            yield client, datasets
        finally:
            client.post("/auth/logout", json={"refresh_token": tokens["refresh_token"]}).raise_for_status()


def test_user_to_report(workspace):
    client, datasets = workspace
    csv = Path(__file__).resolve().parents[1] / "frontend/public/finsight-example.csv"
    response = client.post(
        datasets + "/upload", data={"name": "Тестовый набор"}, files={"file": (csv.name, csv.read_bytes())},
    ).raise_for_status().json()
    base = datasets + "/" + str(response["id"])
    assert wait_for_result(client, base)["imported_rows"] == 53
    assert client.get(base + "/transactions").json()["summary"]["flagged"] == 2

    for model in ["linear_regression", "logistic_regression", "decision_tree"]:
        item = client.post(base + "/experiments", json={
            "model_type": model, "currency": "RUB",
        }).raise_for_status().json()
        path = base + f"/experiments/{item['id']}"
        result = wait_for_result(client, path)
        assert result["prediction_rows"] == 53
        assert ("mae" if model == "linear_regression" else "f1") in result["metrics"]
        forecasts = client.get(path + "/predictions?sample=test").raise_for_status().json()
        assert forecasts["total"] == result["test_rows"]
        assert forecasts["items"][0]["explanation"]

    for kind in ["transactions", "categories", "predictions"]:
        spec = {"report_type": kind}
        if kind == "predictions":
            spec["experiment_id"] = item["id"]
        report = client.post(base + "/reports", json=spec).raise_for_status().json()
        path = base + f"/reports/{report['id']}"
        ready = wait_for_result(client, path)
        download = client.get(path + "/download").raise_for_status()
        assert len(download.content) == ready["file_size_bytes"]
        lines = download.text.splitlines()
        if kind == "categories":
            assert sum(int(line.split(";")[1]) for line in lines[1:]) == 53
        else:
            assert len(lines) == 54


@pytest.mark.skipif(os.getenv("FINSIGHT_LIVE_RATES") != "1", reason="Внешний запрос запускается отдельно")
def test_live_rate(workspace):
    """Отправляем Банку России только дату из учебного файла. 100 JPY проверяют номинал."""
    client, datasets = workspace
    csv = Path(__file__).resolve().parents[1] / "frontend/public/finsight-currency.csv"
    item = client.post(
        datasets + "/upload", data={"name": "Курсы"}, files={"file": (csv.name, csv.read_bytes())},
    ).raise_for_status().json()
    base = datasets + "/" + str(item["id"])
    assert wait_for_result(client, base)["imported_rows"] == 6
    row = client.get(base + "/transactions?currency=JPY").raise_for_status().json()["items"][0]
    path = base + f"/transactions/{row['id']}/conversion"
    result = client.get(path).raise_for_status().json()
    assert result["requested_date"] == "2025-03-06"
    assert result["currency"] == "JPY" and result["nominal"] == 100
    expected = Decimal(row["amount"]) * Decimal(result["rubles"]) / result["nominal"]
    assert Decimal(result["amount_rub"]) == expected.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
    assert client.get(path).raise_for_status().json() == result


def test_invalid_import_does_not_block_next_job(workspace):
    client, datasets = workspace
    bad = client.post(datasets + "/upload", data={"name": "Без сумм"},
                      files={"file": ("bad.csv", b"date\n2025-01-01\n")}).raise_for_status().json()
    path = datasets + f"/{bad['id']}"
    invalid = wait_for_result(client, path, expected=("invalid",))
    assert invalid["imported_rows"] == 0 and "сумм" in invalid["error_message"]
    assert client.get(path + "/transactions").status_code == 409

    good = client.post(datasets + "/upload", data={"name": "Исправленный"},
                       files={"file": ("good.csv", b"amount\n-2.40\n4.50\n")}).raise_for_status().json()
    fixed = datasets + f"/{good['id']}"
    assert wait_for_result(client, fixed)["imported_rows"] == 2
    summary = client.get(fixed + "/transactions").raise_for_status().json()["summary"]
    assert Decimal(summary["balance"]) == Decimal("2.10")


def test_apply_to_labeled_csv(workspace):
    client, datasets = workspace
    files = []
    for split, size, positives in [("train", 480, 64), ("test", 240, 36)]:
        csv = Path(__file__).resolve().parents[1] / f"frontend/public/finsight-ml-{split}.csv"
        response = client.post(
            datasets + "/upload", data={"name": split}, files={"file": (csv.name, csv.read_bytes())},
        ).raise_for_status().json()
        files.append(response["id"])
        base = datasets + "/" + str(files[-1])
        assert wait_for_result(client, base)["imported_rows"] == size
        assert client.get(base + "/profile").raise_for_status().json()[0]["positives"] == positives

    source = datasets + f"/{files[0]}/experiments"
    model = client.post(source, json={"model_type": "decision_tree", "currency": "RUB"}).raise_for_status().json()
    path = source + "/" + str(model["id"])
    initial = wait_for_result(client, path)
    result = client.post(path + "/apply", json={"dataset_id": files[1]}).raise_for_status().json()
    checked = wait_for_result(client, datasets + f"/{files[1]}/experiments/{result['id']}")
    assert checked["train_rows"] == initial["train_rows"]
    assert checked["prediction_rows"] == checked["test_rows"] == 240
    scores = checked["metrics"]
    assert scores["tp"] + scores["fn"] == 36 and scores["tn"] + scores["fp"] == 204
    assert (scores["tp"], scores["fp"], scores["fn"], scores["tn"]) == (29, 5, 7, 199)
    assert scores["f1"] == pytest.approx(58 / 70)


def test_bulk_xml_and_roles_in_two_organizations(workspace):
    """Реальный воркер обрабатывает несколько партий. Роль ограничена своей организацией."""
    client, datasets = workspace
    operation = b"<transaction><amount>-1.25</amount><currency>RUB</currency></transaction>"
    xml = b"<transactions>" + operation * 2005 + b"<transaction/></transactions>"
    result = client.post(datasets + "/upload", data={"name": "XML"},
                         files={"file": ("sample.xml", xml, "application/xml")}).raise_for_status().json()
    path = datasets + "/" + str(result["id"])
    ready = wait_for_result(client, path)
    assert ready["format"] == "xml" and ready["imported_rows"] == 2005
    assert ready["invalid_rows"] == 1 and ready["total_rows"] == 2006
    assert client.get(path + "/issues").json()[0]["row_number"] == 2006
    totals = client.get(path + "/analytics").raise_for_status().json()["summary"]
    assert Decimal(totals["balance"]) == Decimal("-2506.25")

    key = uuid4().hex[:12]
    credentials = {"email": f"viewer-{key}@example.org", "password": uuid4().hex}
    member = client.post("/users/create", json={
        **credentials, "name": "Елена", "second_name": "Синицына",
    }).raise_for_status().json()
    tokens = client.post("/auth/login", json=credentials).raise_for_status().json()
    viewer = {"Authorization": "Bearer " + tokens["access_token"]}
    own = client.post("/organizations/create", headers=viewer, json={
        "name": "Личная организация", "slug": f"private-{key}",
    }).raise_for_status().json()
    assert client.get(path, headers=viewer).status_code == 403
    members = datasets.removesuffix("/datasets") + "/members"
    client.post(members, json={"user_id": member["id"], "role": "viewer"}).raise_for_status()
    assert len(client.get("/organizations", headers=viewer).json()) == 2
    assert client.get(path, headers=viewer).status_code == 200
    assert client.post(path + "/reports", headers=viewer, json={"report_type": "transactions"}).status_code == 403
    assert client.get(f"/organizations/{own['id']}/datasets/{result['id']}", headers=viewer).status_code == 404
    client.delete(members + "/" + str(member["id"])).raise_for_status()
    assert client.get(path, headers=viewer).status_code == 403
    client.post("/auth/logout", json={"refresh_token": tokens["refresh_token"]}).raise_for_status()

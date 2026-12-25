from pathlib import Path

from sqlalchemy import func, select

from backend.app.database.session import get_session
from backend.app.datasets import service
from backend.app.main import app
from backend.app.processing import service as processing
from backend.app.processing.models import Transaction
from backend.tests.integration.helpers import new_organization, new_user, upload


def test_import_transactions_analytics_and_roles(client):
    owner_id, owner = new_user(client, "owner")
    member_id, member = new_user(client, "viewer")
    outsider_id, outsider = new_user(client, "outsider")
    org = new_organization(client, owner, "company")
    other_org = new_organization(client, owner, "branch")
    assert client.get("/users/read_me", headers=owner).json()["id"] == owner_id
    membership = {"user_id": member_id, "role": "viewer"}
    assert client.post(org + "/members", json=membership, headers=owner).status_code == 201
    assert client.post(org + "/members", json=membership, headers=owner).status_code == 409
    assert client.post(org + "/members", json={"user_id": outsider_id, "role": "analyst"},
                       headers=member).status_code == 403
    assert len(client.get(org + "/members", headers=member).json()) == 2

    csv = (Path(__file__).resolve().parents[3] / "frontend/public/finsight-example.csv").read_bytes()
    dataset = upload(client, org, owner, csv)
    assert dataset["status"] == "ready" and dataset["imported_rows"] == 53
    assert client.get(org + "/datasets/list/", headers=member).json()[0]["id"] == dataset["id"]
    base = org + f"/datasets/{dataset['id']}"
    assert client.get(base, headers=outsider).status_code == 403
    assert client.get(other_org + f"/datasets/{dataset['id']}", headers=owner).status_code == 404
    assert client.post(base + "/process", headers=owner).json()["total_rows"] == 53

    params = {"page": 2, "page_size": 5, "sort": "oldest"}
    response = client.get(base + "/transactions", headers=member, params=params).json()
    assert len(response["items"]) == 5 and response["summary"]["total"] == 53
    assert response["items"][0]["source_row_number"] == 7
    assert response["summary"]["flagged"] == 2
    params = {"date_from": "2026-11-10", "date_to": "2026-11-10", "source_label": 1}
    filtered = client.get(base + "/transactions", headers=owner, params=params).json()
    assert filtered["summary"]["total"] == 1
    assert filtered["items"][0]["category"] == "Оборудование"
    assert client.get(base + "/transactions?page_size=500", headers=owner).status_code == 422

    analytics = client.get(base + "/analytics", headers=member).json()
    assert analytics["summary"]["currency"] == "RUB"
    assert len(analytics["timeline"]) == 26
    assert sum(row["count"] for row in analytics["categories"]) == 53

    assert client.post(base + "/experiments", headers=member, json={}).status_code == 403
    model = client.post(base + "/experiments", headers=owner, json={"currency": "RUB"})
    assert model.status_code == 201
    assert model.json()["train_rows"] == 42 and model.json()["test_rows"] == 11
    assert model.json()["metrics"]["mae"] > 0
    change = model.json()["deviations"][0]
    target = client.get(base + "/transactions", headers=owner, params={"row_number": change["row"]}).json()
    assert target["summary"]["total"] == 1
    assert target["items"][0]["amount"] == change["actual"]
    assert target["items"][0]["source_row_number"] == change["row"]
    assert len(client.get(base + "/experiments", headers=member).json()) == 1

    assert client.get(base + "/export/transactions", headers=member).status_code == 403
    report = client.get(base + "/export/transactions", headers=owner, params=params)
    assert len(report.text.splitlines()) == 2 and "Оборудование" in report.text
    assert "Продажи" in client.get(base + "/export/categories", headers=owner).text


def test_invalid_rows_and_mixed_currencies(client):
    _, owner = new_user(client, "tester")
    org = new_organization(client, owner, "company")
    invalid = upload(client, org, owner, b"date,wrong\n2026-01-02,3\n")
    assert invalid["status"] == "invalid" and invalid["error_message"]

    dataset = upload(client, org, owner, b"amount,currency,description\n1,RUB,=SUM(1)\n2,USD,item\nx,USD,bad\n")
    assert dataset["invalid_rows"] == 1 and dataset["valid_rows"] == 2
    base = org + f"/datasets/{dataset['id']}"
    assert client.get(base + "/issues", headers=owner).json()[0]["row_number"] == 4
    stats = client.get(base + "/transactions", headers=owner).json()["summary"]
    assert stats["mixed"] and stats["balance"] is None
    usd = client.get(base + "/analytics?currency=USD", headers=owner).json()
    assert usd["summary"]["currency"] == "USD" and usd["summary"]["total"] == 1
    assert usd["summary"]["balance"] == "2.0000"
    assert client.get(base + "/export/categories", headers=owner).status_code == 422
    assert "'=SUM(1)" in client.get(base + "/export/transactions", headers=owner).text
    assert client.post(base + "/experiments", json={"currency": "USD"}, headers=owner).status_code == 422
    assert client.get(base + "/analytics?date_from=2026-03-01&date_to=2026-02-01", headers=owner).status_code == 422


def test_search_timeline_and_exact_amounts(client):
    _, owner = new_user(client, "search")
    org = new_organization(client, owner, "company")
    dataset = upload(client, org, owner, (
        "Дата;Сумма;Описание;Категория\n"
        "2026-12-30T21:45:00Z;9999999999999999,1234;Заказ № 1;Техника\n"
        "2027-01-02;0,0001;Кэшбэк 1%;Бонус\n"
        "2027-01-02;-0,0002;Заказ № 2;Товары\n"
    ).encode())
    base = org + f"/datasets/{dataset['id']}"
    for query, count in [("зАкАз", 2), ("ТЕХНИКА", 1), ("%", 1), ("_", 0)]:
        page = client.get(base + "/transactions", params={"q": query}, headers=owner).json()
        assert page["summary"]["total"] == count
    result = client.get(base + "/analytics", headers=owner).json()
    assert result["summary"]["balance"] == "9999999999999999.1233"
    assert [point["date"] for point in result["timeline"]] == ["2026-12-31", "2027-01-01", "2027-01-02"]
    assert result["timeline"][1] == {"date": "2027-01-01", "income": "0", "expense": "0"}
    for direction, count in [("expense", 1), ("income", 2)]:
        response = client.get(base + "/transactions", headers=owner, params={"direction": direction})
        assert response.json()["summary"]["total"] == count
    page = client.get(base + "/transactions", params={"category": "Бонус"}, headers=owner).json()
    assert page["summary"]["income"] == "0.0001"


def test_login_refresh_logout_and_profile_access(client):
    user_id, headers = new_user(client, "account")
    other_id, other_headers = new_user(client, "other")
    assert client.get("/health").json() == {"status": "ok"}
    assert client.get(f"/users/{user_id}").status_code == 401
    assert client.get(f"/users/{user_id}", headers=headers).status_code == 200
    assert client.get(f"/users/{other_id}", headers=headers).status_code == 404
    assert client.get(f"/users/{user_id}", headers=other_headers).status_code == 404
    assert client.get("/users/read_me", headers={"Authorization": "Bearer expired"}).status_code == 401
    credentials = {"email": "account@example.org", "password": "test-password"}
    assert client.post("/auth/login", json={**credentials, "password": "wrong"}).status_code == 401
    assert client.post("/users/create", json={
        **credentials, "name": "Иван", "second_name": "Иванов",
    }).status_code == 409

    original = client.post("/auth/login", json=credentials).json()
    old_token = {"refresh_token": original["refresh_token"]}
    rotated = client.post("/auth/refresh", json=old_token).json()
    assert rotated["refresh_token"] != old_token["refresh_token"]
    old_access = {"Authorization": "Bearer " + original["access_token"]}
    new_access = {"Authorization": "Bearer " + rotated["access_token"]}
    assert client.get("/users/read_me", headers=old_access).status_code == 401
    assert client.get("/users/read_me", headers=new_access).status_code == 200
    assert client.post("/auth/refresh", json=old_token).status_code == 401
    new_token = {"refresh_token": rotated["refresh_token"]}
    assert client.post("/auth/logout", json=new_token).status_code == 204
    assert client.get("/users/read_me", headers=new_access).status_code == 401
    assert client.get("/users/read_me", headers=headers).status_code == 200
    assert client.post("/auth/refresh", json=new_token).status_code == 401
    assert client.post("/auth/logout", json=new_token).status_code == 401


def test_analyst_and_organization_boundaries(client):
    _, owner = new_user(client, "boss")
    analyst_id, analyst = new_user(client, "analyst")
    org = new_organization(client, owner, "company")
    private = new_organization(client, owner, "private")
    assert client.get(org, headers=analyst).status_code == 403
    assert client.get(org + "/members", headers=analyst).status_code == 403
    assert client.get("/organizations", headers=analyst).json() == []
    assert client.post("/organizations/create", headers=owner,
                       json={"name": "Дубликат", "slug": "company"}).status_code == 409
    assert client.post(org + "/members", headers=owner, json={
        "user_id": 404, "role": "analyst",
    }).status_code == 404
    assert client.post(org + "/members", headers=owner, json={
        "user_id": analyst_id, "role": "analyst",
    }).status_code == 201
    assert client.get(org, headers=analyst).status_code == 200
    assert len(client.get("/organizations", headers=analyst).json()) == 1
    dataset = upload(client, org, analyst, b"amount,category\n" + b"1,A\n2,B\n" * 10)
    path = f"/datasets/{dataset['id']}"
    assert client.post(org + path + "/experiments", headers=analyst, json={}).status_code == 201
    assert client.get(org + path + "/export/categories", headers=analyst).status_code == 200
    for action in ("/transactions", "/issues", "/analytics", "/experiments", "/export/transactions"):
        assert client.get(private + path + action, headers=analyst).status_code == 403
        assert client.get(private + path + action, headers=owner).status_code == 404
    assert client.post(private + path + "/process", headers=analyst).status_code == 403
    assert client.post(private + path + "/experiments", headers=owner, json={}).status_code == 404


def test_import_rollback_and_retry(client, monkeypatch):
    _, owner = new_user(client, "importer")
    org = new_organization(client, owner, "company")
    bad = upload(client, org, owner, b"amount,category\n" + b"42,ok\n" * 1001 + b'5,"broken')
    assert bad["status"] == "invalid" and bad["imported_rows"] == 0
    base = org + f"/datasets/{bad['id']}"
    assert client.get(base + "/transactions", headers=owner).status_code == 409
    # Проверяем сами записи, а не только счётчики и статус.
    for session in app.dependency_overrides[get_session]():
        assert session.scalar(select(func.count()).select_from(Transaction)) == 0

    def failed_read(*args):
        raise OSError("Temporary error")

    with monkeypatch.context() as patch:
        patch.setattr(processing, "read_transactions", failed_read)
        failed = upload(client, org, owner, b"amount\n10\n20\n")
    assert failed["status"] == "failed"
    base = org + f"/datasets/{failed['id']}"
    for _ in range(2):
        result = client.post(base + "/process", headers=owner).json()
        assert result["status"] == "ready" and result["error_message"] is None
    assert client.get(base + "/transactions", headers=owner).json()["summary"]["total"] == 2


def test_rejected_files_and_issue_limit(client, monkeypatch, tmp_path):
    _, owner = new_user(client, "limits")
    org = new_organization(client, owner, "company")
    with monkeypatch.context() as patch:
        patch.setattr(service, "MAX_FILE_SIZE", 10)
        for filename, contents, code in [
            ("bad.csv", b"", 422), ("long.csv", b"amount\n100\n", 413), ("test.exe", b"amount\n1\n", 422),
        ]:
            response = client.post(
                org + "/datasets/upload", headers=owner, data={"name": "Тест"},
                files={"file": (filename, contents, "text/csv")},
            )
            assert response.status_code == code
        assert not list(tmp_path.rglob("*.csv"))
        assert client.get(org + "/datasets/list/", headers=owner).json() == []
    # Первая партия целиком состоит из ошибок.
    monkeypatch.setattr(processing, "BATCH_SIZE", 100)
    dataset = upload(client, org, owner, b"amount\n" + b"bad\n" * 125)
    assert dataset["status"] == "invalid" and dataset["invalid_rows"] == 125
    issues = client.get(org + f"/datasets/{dataset['id']}/issues", headers=owner).json()
    assert len(issues) == 100
    assert issues[0]["row_number"] == 2 and issues[-1]["row_number"] == 101


def test_streamed_exports_keep_batch_boundaries(client):
    _, owner = new_user(client, "reports")
    org = new_organization(client, owner, "company")
    text = "amount,category,id\n" + "".join(f"1,C{i},{i}\n" for i in range(1001))
    dataset = upload(client, org, owner, text.encode())
    base = org + f"/datasets/{dataset['id']}"
    for kind in ("transactions", "categories"):
        result = client.get(base + "/export/" + kind, headers=owner)
        assert result.status_code == 200 and result.text.count("\ufeff") == 1
        lines = result.text.splitlines()
        assert len(lines) == 1002
        values = {line.split(";")[0] for line in lines[1:]}
        prefix = "C" if kind == "categories" else ""
        assert values == {f"{prefix}{i}" for i in range(1001)}

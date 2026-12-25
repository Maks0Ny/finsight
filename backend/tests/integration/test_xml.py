from pathlib import Path

from sqlalchemy import func, select

from backend.app.database.session import get_session
from backend.app.main import app
from backend.app.processing.models import Transaction
from backend.tests.integration.helpers import new_organization, new_user, upload

PUBLIC = Path(__file__).resolve().parents[3] / "frontend/public"


def test_xml_upload_issues_and_export(client, tmp_path):
    _, owner = new_user(client, "xml")
    org = new_organization(client, owner, "company")
    result = upload(client, org, owner, (PUBLIC / "finsight-check.xml").read_bytes(), "check.XML")
    assert result["format"] == "xml" and result["adapter_name"] == "xml_transactions"
    assert result["status"] == "ready" and result["total_rows"] == 8
    assert result["imported_rows"] == 6 and result["invalid_rows"] == 2
    assert len(list(tmp_path.rglob("*.xml"))) == 1
    path = org + f"/datasets/{result['id']}"
    issues = client.get(path + "/issues", headers=owner).json()
    assert [issue["row_number"] for issue in issues] == [7, 8]
    page = client.get(path + "/transactions?row_number=1", headers=owner).json()
    assert page["summary"]["total"] == 1
    assert page["items"][0]["source_transaction_id"] == "demo-01"
    report = client.get(path + "/export/transactions?currency=USD", headers=owner)
    assert report.status_code == 200 and len(report.text.splitlines()) == 3


def test_xml_error_after_committed_batch_clears_rows(client):
    _, owner = new_user(client, "xmlbatch")
    org = new_organization(client, owner, "batch")
    body = b"<transactions>" + b"<transaction><amount>12.34</amount></transaction>" * 2000
    result = upload(client, org, owner, body + b"</broken>", "bad.xml")
    assert result["status"] == "invalid" and result["imported_rows"] == 0
    assert "XML" in result["error_message"]
    for session in app.dependency_overrides[get_session]():
        assert session.scalar(select(func.count()).select_from(Transaction)) == 0


def test_xml_model_can_be_applied_to_csv(client):
    _, owner = new_user(client, "xmlmodel")
    org = new_organization(client, owner, "model")
    xml = upload(client, org, owner, (PUBLIC / "finsight-example.xml").read_bytes(), "example.xml")
    csv = upload(client, org, owner, (PUBLIC / "finsight-ml-test.csv").read_bytes())
    path = org + f"/datasets/{xml['id']}/experiments"
    model = client.post(path, headers=owner, json={"model_type": "decision_tree", "currency": "RUB"}).json()
    assert model["status"] == "succeeded" and model["prediction_rows"] == 53
    response = client.post(path + f"/{model['id']}/apply", headers=owner, json={"dataset_id": csv["id"]})
    assert response.status_code == 201
    assert response.json()["prediction_rows"] == 240 and response.json()["test_rows"] == 240

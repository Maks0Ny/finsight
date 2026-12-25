import json
from pathlib import Path

from backend.app.main import app


def test_published_contract_matches_fastapi():
    # После изменения роутера снимок можно обновить по инструкции в docs/TESTS.md.
    path = Path(__file__).resolve().parents[3] / "docs" / "openapi.json"
    schema = app.openapi()
    assert json.loads(path.read_text(encoding="utf-8-sig")) == schema
    upload = schema["paths"]["/organizations/{organization_id}/datasets/upload"]["post"]
    body = upload["requestBody"]["content"]["multipart/form-data"]["schema"]
    form = schema["components"]["schemas"][body["$ref"].split("/")[-1]]
    assert form["properties"]["file"]["format"] == "binary"
    assert upload["security"] and "413" in upload["responses"]

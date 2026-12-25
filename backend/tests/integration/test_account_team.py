from sqlalchemy import select

from backend.app.auth.models import AuthSession
from backend.app.auth.security import verify_password
from backend.app.database.session import get_session
from backend.app.main import app
from backend.app.users.models import User
from backend.tests.integration.helpers import new_organization, new_user, upload


def test_password_change_revokes_all_devices_and_hides_password(client):
    user_id, headers = new_user(client, "account")
    credentials = {"email": "ACCOUNT@example.org", "password": "test-password"}
    device = client.post("/auth/login", json=credentials).json()
    other = {"Authorization": "Bearer " + device["access_token"]}
    patch = {"name": "  Мария ", "middle_name": "Петровна"}
    changed = client.patch("/users/read_me", headers=headers, json=patch).json()
    assert changed["name"] == "Мария" and changed["second_name"] == "Тест"
    assert client.patch("/users/read_me", headers=headers, json={"middle_name": None}).json()["middle_name"] is None
    for invalid in [{}, {"name": None}, {"second_name": " "}, {"email": "other@example.org"}]:
        assert client.patch("/users/read_me", headers=headers, json=invalid).status_code == 422

    path = "/users/change-password"
    reset = {"current_password": credentials["password"], "new_password": "updated-password"}
    for values in [{"current_password": "wrong"}, {"new_password": "test-password"}, {"new_password": "tiny"}]:
        response = client.post(path, headers=headers, json={**reset, **values})
        assert response.status_code == 422
        assert "test-password" not in response.text and "tiny" not in response.text
    assert client.get("/users/read_me", headers=other).status_code == 200
    assert client.post(path, headers=headers, json=reset).status_code == 204
    for token in [other, headers]:
        assert client.get("/users/read_me", headers=token).status_code == 401
    assert client.post("/auth/refresh", json={"refresh_token": device["refresh_token"]}).status_code == 401
    assert client.post("/auth/login", json=credentials).status_code == 401
    credentials["password"] = reset["new_password"]
    assert client.post("/auth/login", json=credentials).status_code == 200
    for session in app.dependency_overrides[get_session]():
        account = session.get(User, user_id)
        assert account.password_hash != credentials["password"]
        assert verify_password(credentials["password"], account.password_hash)
        assert device["refresh_token"] not in session.scalars(select(AuthSession.token_hash)).all()


def test_edit_organization_roles_and_rejoin(client):
    owner_id, owner = new_user(client, "boss")
    user_id, member = new_user(client, "analyst")
    org = new_organization(client, owner, "company")
    members = org + "/members"
    person = members + f"/{user_id}"
    info = {"user_id": user_id, "role": "analyst"}
    assert client.post(members, headers=owner, json=info).status_code == 201
    update = {"name": "Команда", "base_currency": "EUR", "timezone": "UTC"}
    assert client.patch(org, headers=member, json=update).status_code == 403
    assert client.patch(org, headers=owner, json={**update, "timezone": "Not/AZone"}).status_code == 422
    assert client.patch(org, headers=owner, json=update).json()["timezone"] == "UTC"
    assert client.delete(members + f"/{owner_id}", headers=owner).status_code == 403
    assert client.patch(person, headers=member, json={"role": "viewer"}).status_code == 403
    assert client.patch(person, headers=owner, json={"role": "owner"}).status_code == 422
    assert client.patch(person, headers=owner, json={"role": "viewer"}).status_code == 204
    assert client.get(members, headers=member).json()[-1]["role"] == "viewer"
    assert client.get(org + "/events", headers=member).status_code == 403
    assert client.delete(person, headers=owner).status_code == 204
    assert client.delete(person, headers=owner).status_code == 404
    assert client.get(members, headers=member).status_code == 403
    assert client.get("/organizations", headers=member).json() == []
    assert client.post(members, headers=owner, json=info).status_code == 201
    assert len(client.get(members, headers=owner).json()) == 2
    actions = client.get(org + "/events?limit=3", headers=owner).json()
    assert [row["action"] for row in actions] == ["member.added", "member.removed", "member.viewer"]
    assert all(row["actor_user_id"] == owner_id for row in actions)


def test_archive_is_scoped_owner_only_and_reversible(client):
    _, owner = new_user(client, "owner")
    member_id, member = new_user(client, "reader")
    org = new_organization(client, owner, "company")
    client.post(org + "/members", headers=owner, json={"user_id": member_id, "role": "analyst"})
    dataset = upload(client, org, owner, b"amount\n55\n")
    base = org + f"/datasets/{dataset['id']}"
    unknown = org + "/datasets/999/archive"
    assert client.patch(unknown, headers=owner, json={"archived": True}).status_code == 404
    archive = org + "/datasets/list/?archived=true"
    assert client.get(archive, headers=member).status_code == 403
    assert client.patch(base + "/archive", headers=member, json={"archived": True}).status_code == 403
    for _ in range(2):
        result = client.patch(base + "/archive", headers=owner, json={"archived": True})
        assert result.json()["archived_at"]
    assert client.get(org + "/datasets/list/", headers=owner).json() == []
    assert client.get(archive, headers=owner).json()[0]["id"] == dataset["id"]
    for path in ["", "/transactions", "/issues", "/profile", "/reports", "/experiments"]:
        assert client.get(base + path, headers=owner).status_code == 404
    assert client.post(base + "/process", headers=owner).status_code == 404
    assert client.patch(base + "/archive", headers=owner, json={"archived": False}).status_code == 200
    assert client.get(base + "/transactions", headers=member).json()["summary"]["total"] == 1

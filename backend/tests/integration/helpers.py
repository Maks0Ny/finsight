def new_user(client, name):
    credentials = {"email": f"{name}@example.org", "password": "test-password"}
    response = client.post("/users/create", json={
        **credentials, "name": name, "second_name": "Тест", "middle_name": None,
    })
    assert response.status_code == 201
    token = client.post("/auth/login", json=credentials).json()["access_token"]
    return response.json()["id"], {"Authorization": f"Bearer {token}"}


def new_organization(client, headers, slug):
    response = client.post("/organizations/create", headers=headers, json={"name": "Тест", "slug": slug})
    assert response.status_code == 201
    return f"/organizations/{response.json()['id']}"


def upload(client, organization, headers, content, filename="sample.csv"):
    response = client.post(
        organization + "/datasets/upload", headers=headers,
        data={"name": "Операции"}, files={"file": (filename, content)},
    )
    assert response.status_code == 201
    return response.json()

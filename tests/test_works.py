import pytest
from db_models import WorkRecord
from auth import create_access_token
from db_models import UserRecord


def test_empty_works(client):
    response = client.get("/works")

    assert response.status_code == 200
    assert response.json() == []


def test_get_works(client, db_session):
    work = WorkRecord(title="终将成为你")
    db_session.add(work)
    db_session.commit()

    response = client.get("/works")

    assert response.status_code == 200
    data = response.json()

    assert len(data) == 1
    assert data[0]["title"] == "终将成为你"


def test_database_isolation(client):
    response = client.get("/works")

    assert response.status_code == 200
    assert response.json() == []


@pytest.mark.parametrize(
    "skip, limit, expected_status",
    [
        (0, 10, 200),
        (0, 1, 200),
        (0, 100, 200),
        (-1, 10, 422),
        (0, 0, 422),
        (0, 101, 422),
    ],
)
def test_pagination(client, skip, limit, expected_status):
    response = client.get(
        "/works",
        params={"skip": skip, "limit": limit},
    )

    assert response.status_code == expected_status


def test_work_crud(client, db_session):
    admin = UserRecord(
        username="admin",
        email="admin@example.com",
        hashed_password="unused",
        role="admin",
    )
    db_session.add(admin)
    db_session.commit()

    token = create_access_token(admin.id)
    headers = {"Authorization": f"Bearer {token}"}

    # Create
    response = client.post(
        "/works",
        json={"title": "终将成为你"},
        headers=headers,
    )
    assert response.status_code == 201
    work_id = response.json()["id"]

    # Read
    response = client.get(f"/works/{work_id}")
    assert response.status_code == 200
    assert response.json()["title"] == "终将成为你"

    # Update
    response = client.patch(
        f"/works/{work_id}",
        json={"description": "测试简介"},
        headers=headers,
    )
    assert response.status_code == 200
    assert response.json()["description"] == "测试简介"

    # Delete
    response = client.delete(
        f"/works/{work_id}",
        headers=headers,
    )
    assert response.status_code == 204

    # Verify deletion
    response = client.get(f"/works/{work_id}")
    assert response.status_code == 404

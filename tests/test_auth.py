import pytest
from fastapi import HTTPException

from auth import get_password_hash, password_hash, require_admin
from db_models import UserRecord


def test_password_hash():
    password = "test123456"
    assert get_password_hash(password) != password


def test_verify_correct_password():
    hashed = get_password_hash("test123456")
    assert password_hash.verify("test123456", hashed)


def test_verify_wrong_password():
    hashed = get_password_hash("test123456")
    assert not password_hash.verify("wrong_password", hashed)


def test_password_hash_salt():
    password = "test123456"
    assert get_password_hash(password) != get_password_hash(password)


def test_require_admin_reject_user():
    user = UserRecord(role="user")

    with pytest.raises(HTTPException) as exc:
        require_admin(user)

    assert exc.value.status_code == 403
    assert exc.value.detail == "Admin permission required"


def test_require_admin_accept_admin():
    user = UserRecord(role="admin")
    assert require_admin(user) is None


def test_register(client, registered_user):
    response = client.post(
        "/auth/login",
        data={
            "username": registered_user["username"],
            "password": registered_user["password"],
        },
    )
    assert response.status_code == 200


def test_duplicate_register(client, registered_user):
    response = client.post("/auth/register", json=registered_user)
    assert response.status_code == 409


def test_login(tokens):
    assert tokens["access_token"]
    assert tokens["refresh_token"]
    assert tokens["token_type"] == "bearer"


def test_wrong_password(client, registered_user):
    response = client.post(
        "/auth/login",
        data={
            "username": registered_user["username"],
            "password": "wrong_password",
        },
    )
    assert response.status_code == 401


def test_me_without_token(client):
    response = client.get("/auth/me")
    assert response.status_code == 401


def test_me_with_token(client, registered_user, tokens):
    response = client.get(
        "/auth/me",
        headers={"Authorization": f"Bearer {tokens['access_token']}"},
    )

    assert response.status_code == 200
    assert response.json()["username"] == registered_user["username"]
    assert response.json()["role"] == "user"
    assert "hashed_password" not in response.json()


def test_user_cannot_delete_work(client, tokens):
    response = client.delete(
        "/works/1",
        headers={"Authorization": f"Bearer {tokens['access_token']}"},
    )

    assert response.status_code == 403
    assert response.json()["detail"] == "Admin permission required"


def test_refresh_rotation(client, tokens):
    old_token = tokens["refresh_token"]

    response = client.post(
        "/auth/refresh",
        json={"refresh_token": old_token},
    )

    assert response.status_code == 200

    new_token = response.json()["refresh_token"]
    assert new_token != old_token

    # 复用已经使用过的旧 Token
    response = client.post(
        "/auth/refresh",
        json={"refresh_token": old_token},
    )
    assert response.status_code == 400

    # 检查整个 Token Family 是否已经撤销
    response = client.post(
        "/auth/refresh",
        json={"refresh_token": new_token},
    )
    assert response.status_code == 400


def test_logout(client, tokens):
    refresh_token = tokens["refresh_token"]

    response = client.post(
        "/auth/logout",
        json={"refresh_token": refresh_token},
    )
    assert response.status_code == 204

    response = client.post(
        "/auth/refresh",
        json={"refresh_token": refresh_token},
    )
    assert response.status_code == 400

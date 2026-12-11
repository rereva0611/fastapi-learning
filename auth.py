from typing import Annotated
from fastapi import Depends, Header, HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session
from db_models import UserRecord
from pwdlib import PasswordHash
import os
import jwt
from datetime import datetime, timedelta, timezone

# 仅供本地学习：客户端可以伪造 X-User-ID，不是真实身份认证。
users = {
    1: {"id": 1, "username": "alice", "role": "user"},
    2: {"id": 2, "username": "bob", "role": "reviewer"},
    3: {"id": 3, "username": "charlie", "role": "admin"},
}


def get_current_user(x_user_id: Annotated[int | None, Header()] = None) -> dict:
    if x_user_id is None or x_user_id not in users:
        raise HTTPException(status_code=401, detail="Authentication required")
    return users[x_user_id]


def require_admin(user: Annotated[dict, Depends(get_current_user)]) -> dict:
    if user["role"] != "admin":
        raise HTTPException(status_code=403, detail="Admin permission required")
    return user


def require_reviewer(user: Annotated[dict, Depends(get_current_user)]) -> dict:
    if user["role"] not in ["reviewer", "admin"]:
        raise HTTPException(status_code=403, detail="Reviewer permission required")
    return user


from pwdlib import PasswordHash

password_hash = PasswordHash.recommended()


def get_password_hash(password: str) -> str:
    return password_hash.hash(password)


def verify_password(password: str, hashed_password: str) -> bool:
    return password_hash.verify(password, hashed_password)


def get_user_by_email(db: Session, email: str) -> UserRecord | None:
    return db.scalar(select(UserRecord).where(UserRecord.email == email))


def authenticate_user(db: Session, username: str, password: str) -> UserRecord | None:
    user = db.scalar(select(UserRecord).where(UserRecord.username == username))

    if user is None:
        verify_password(password, DUMMY_HASH)
        return None

    if not verify_password(password, user.hashed_password):
        return None

    return user


DUMMY_HASH = get_password_hash("dummy-password")


SECRET_KEY = os.environ["JWT_SECRET_KEY"]
ALGORITHM = "HS256"
ACCESS_TOKEN_EXPIRE_MINUTES = 30


def create_access_token(user_id: int) -> str:
    expire = datetime.now(timezone.utc) + timedelta(minutes=ACCESS_TOKEN_EXPIRE_MINUTES)

    payload = {"sub": str(user_id), "exp": expire}

    return jwt.encode(payload, SECRET_KEY, algorithm=ALGORITHM)


def decode_access_token(token: str) -> dict:
    return jwt.decode(
        token, SECRET_KEY, algorithms=[ALGORITHM], options={"require": ["exp", "sub"]}
    )

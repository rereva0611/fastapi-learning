from typing import Annotated
from fastapi import Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session
from db_models import UserRecord
from pwdlib import PasswordHash
import os
import jwt
import time
from datetime import datetime, timedelta, timezone
from fastapi.security import OAuth2PasswordBearer
from database import DBSession
from jwt.exceptions import InvalidTokenError
from pwdlib import PasswordHash
from db_models import RefreshTokenRecord
import secrets
import hashlib
from sqlalchemy import update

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
REFRESH_TOKEN_EXPIRE_DAYS = 7

oauth2_scheme = OAuth2PasswordBearer(tokenUrl="auth/login")
TokenDep = Annotated[str, Depends(oauth2_scheme)]


def create_access_token(user_id: int) -> str:
    expire = datetime.now(timezone.utc) + timedelta(minutes=ACCESS_TOKEN_EXPIRE_MINUTES)

    payload = {"sub": str(user_id), "exp": expire}

    return jwt.encode(payload, SECRET_KEY, algorithm=ALGORITHM)


def create_refresh_token() -> str:
    return secrets.token_urlsafe(32)


def hash_refresh_token(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


def decode_access_token(token: str) -> dict:
    return jwt.decode(
        token, SECRET_KEY, algorithms=[ALGORITHM], options={"require": ["exp", "sub"]}
    )


def get_current_user(token: TokenDep, db: DBSession) -> UserRecord:

    credentials_exception = HTTPException(
        status_code=401,
        detail="Invalid authentication credentials",
        headers={"WWW-Authenticate": "Bearer"},
    )

    try:
        payload = decode_access_token(token)
        user_id = int(payload["sub"])

        if not 0 < user_id <= 2**63 - 1:
            raise credentials_exception

    except (InvalidTokenError, ValueError, TypeError) as exc:
        raise credentials_exception from exc

    user = db.get(UserRecord, user_id)

    if user is None:
        raise credentials_exception

    if not user.is_active:
        raise HTTPException(status_code=403, detail="User account is inactive")

    return user


CurrentUser = Annotated[UserRecord, Depends(get_current_user)]


def require_admin(user: CurrentUser) -> UserRecord:
    if user.role != "admin":
        raise HTTPException(status_code=403, detail="Admin permission required")

    return user


AdminUser = Annotated[UserRecord, Depends(require_admin)]


def require_reviewer(user: CurrentUser) -> UserRecord:
    if user.role not in ("admin", "reviewer"):
        raise HTTPException(status_code=403, detail="Reviewer permission required")

    return user


ReviewerUser = Annotated[UserRecord, Depends(require_reviewer)]


def issue_refresh_token(
    db: Session,
    user_id: int,
    *,
    family_id: str | None = None,
    expires_at: int | None = None,
) -> str:
    token = create_refresh_token()
    now = int(time.time())

    record = RefreshTokenRecord(
        user_id=user_id,
        token_hash=hash_refresh_token(token),
        family_id=(secrets.token_hex(16) if family_id is None else family_id),
        created_at=now,
        expires_at=(
            now + REFRESH_TOKEN_EXPIRE_DAYS * 86400
            if expires_at is None
            else expires_at
        ),
        used_at=None,
        revoked_at=None,
    )

    db.add(record)
    return token


def revoke_refresh_family(db: Session, family_id: str) -> None:
    stmt = (
        update(RefreshTokenRecord)
        .where(
            RefreshTokenRecord.family_id == family_id,
            RefreshTokenRecord.revoked_at.is_(None),
        )
        .values(revoked_at=int(time.time()))
    )

    db.execute(stmt)


def revoke_refresh_token(db: Session, token: str) -> None:
    record = db.scalar(
        select(RefreshTokenRecord).where(
            RefreshTokenRecord.token_hash == hash_refresh_token(token)
        )
    )

    if record is not None:
        revoke_refresh_family(db, record.family_id)

    db.commit()


def rotate_refresh_token(db: Session, token: str) -> tuple[str, str]:

    now = int(time.time())
    token_hash = hash_refresh_token(token)

    stmt = (
        update(RefreshTokenRecord)
        .where(
            RefreshTokenRecord.token_hash == token_hash,
            RefreshTokenRecord.used_at.is_(None),
            RefreshTokenRecord.revoked_at.is_(None),
            RefreshTokenRecord.expires_at > now,
        )
        .values(used_at=now)
    )

    result = db.execute(stmt)

    record = db.scalar(
        select(RefreshTokenRecord).where(RefreshTokenRecord.token_hash == token_hash)
    )

    if result.rowcount != 1:
        if (
            record is not None
            and record.used_at is not None
            and record.revoked_at is None
            and record.expires_at > now
        ):
            revoke_refresh_family(db, record.family_id)
            db.commit()
        else:
            db.rollback()

        raise HTTPException(status_code=400, detail="Invalid refresh token")

    user = db.get(UserRecord, record.user_id)

    if user is None or not user.is_active:
        revoke_refresh_family(db, record.family_id)
        db.commit()

        raise HTTPException(status_code=403, detail="User unavailable")

    new_access_token = create_access_token(user.id)

    new_refresh_token = issue_refresh_token(
        db, user.id, family_id=record.family_id, expires_at=record.expires_at
    )

    db.commit()

    return new_access_token, new_refresh_token


def revoke_all_refresh_tokens(db: Session, user_id: int) -> None:
    stmt = (
        update(RefreshTokenRecord)
        .where(
            RefreshTokenRecord.user_id == user_id,
            RefreshTokenRecord.revoked_at.is_(None),
        )
        .values(revoked_at=int(time.time()))
    )
    db.execute(stmt)
    db.commit()

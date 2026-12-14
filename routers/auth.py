import sqlite3
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Response
from fastapi.security import OAuth2PasswordRequestForm
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError

from auth import (
    CurrentUser,
    authenticate_user,
    create_access_token,
    get_password_hash,
    issue_refresh_token,
    revoke_all_refresh_tokens,
    revoke_refresh_token,
    rotate_refresh_token,
)
from database import DBSession
from db_models import UserRecord
from user_models import RefreshRequest, Token, UserCreate, UserResponse

router = APIRouter(prefix="/auth", tags=["Auth"])


@router.post("/register", response_model=UserResponse, status_code=201)
def register(user: UserCreate, db: DBSession):
    existing_user_id = db.scalar(
        select(UserRecord.id).where(UserRecord.username == user.username)
    )
    if existing_user_id is not None:
        raise HTTPException(status_code=409, detail="Username already exists")

    existing_email_user_id = db.scalar(
        select(UserRecord.id).where(UserRecord.email == user.email)
    )
    if existing_email_user_id is not None:
        raise HTTPException(status_code=409, detail="Email already exists")

    record = UserRecord(
        username=user.username,
        email=user.email,
        hashed_password=get_password_hash(user.password),
    )
    db.add(record)
    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()

        code = getattr(exc.orig, "sqlite_errorcode", None)

        if code == sqlite3.SQLITE_CONSTRAINT_UNIQUE:
            raise HTTPException(
                status_code=409, detail="Username or email already exists"
            ) from exc

        raise

    db.refresh(record)
    return record


@router.post("/login", response_model=Token)
def login(
    form: Annotated[OAuth2PasswordRequestForm, Depends()],
    db: DBSession,
    response: Response,
):
    if not (1 <= len(form.username) <= 32 and 1 <= len(form.password) <= 128):
        raise HTTPException(
            status_code=422,
            detail="Username must be 1-32 characters and password 1-128 characters",
        )

    authenticated_user = authenticate_user(db, form.username, form.password)

    if authenticated_user is None:
        raise HTTPException(status_code=401, detail="Incorrect username or password")

    if not authenticated_user.is_active:
        raise HTTPException(status_code=403, detail="User account is inactive")

    access_token = create_access_token(authenticated_user.id)
    refresh_token = issue_refresh_token(db, authenticated_user.id)
    db.commit()

    response.headers["Cache-Control"] = "no-store"
    response.headers["Pragma"] = "no-cache"
    return Token(access_token=access_token, refresh_token=refresh_token)


@router.post("/refresh", response_model=Token)
def refresh(data: RefreshRequest, db: DBSession, response: Response):
    access_token, refresh_token = rotate_refresh_token(db, data.refresh_token)

    response.headers["Cache-Control"] = "no-store"
    response.headers["Pragma"] = "no-cache"
    return Token(access_token=access_token, refresh_token=refresh_token)


@router.post("/logout", status_code=204)
def logout(data: RefreshRequest, db: DBSession):
    revoke_refresh_token(db, data.refresh_token)


@router.post("/logout-all", status_code=204)
def logout_all(user: CurrentUser, db: DBSession):
    revoke_all_refresh_tokens(db, user.id)


@router.get("/me", response_model=UserResponse)
def get_me(user: CurrentUser):
    return user

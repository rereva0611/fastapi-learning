from fastapi import APIRouter, HTTPException
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from database import DBSession
from db_models import UserRecord
from user_models import UserCreate, UserResponse
import sqlite3
from user_models import UserCreate, UserResponse, UserLogin
from auth import get_password_hash, authenticate_user
from user_models import Token
from auth import create_access_token
from auth import TokenDep
from auth import CurrentUser
from fastapi.security import OAuth2PasswordRequestForm
from typing import Annotated
from fastapi import Depends
from auth import issue_refresh_token
from auth import rotate_refresh_token
from user_models import RefreshRequest
from auth import revoke_refresh_token, revoke_all_refresh_tokens
from fastapi import Response

router = APIRouter(prefix="/auth", tags=["Auth"])


@router.post("/register", response_model=UserResponse, status_code=201)
def register(user: UserCreate, db: DBSession):
    stmt1 = select(UserRecord).where(UserRecord.username == user.username)

    existing_user = db.scalar(stmt1)

    if existing_user is not None:
        raise HTTPException(status_code=409, detail="Username already exists")

    stmt2 = select(UserRecord).where(UserRecord.email == user.email)

    existing_mail = db.scalar(stmt2)

    if existing_mail is not None:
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
def login(form: Annotated[OAuth2PasswordRequestForm, Depends()], db: DBSession):
    authenticated_user = authenticate_user(db, form.username, form.password)

    if authenticated_user is None:
        raise HTTPException(status_code=401, detail="Incorrect username or password")

    if not authenticated_user.is_active:
        raise HTTPException(status_code=403, detail="User account is inactive")

    access_token = create_access_token(authenticated_user.id)

    refresh_token = issue_refresh_token(db, authenticated_user.id)

    db.commit()

    return Token(access_token=access_token, refresh_token=refresh_token)


@router.get("/me", response_model=UserResponse)
def get_me(user: CurrentUser):
    return user


@router.post("/refresh", response_model=Token)
def refresh(data: RefreshRequest, db: DBSession):
    access_token, refresh_token = rotate_refresh_token(db, data.refresh_token)

    return Token(access_token=access_token, refresh_token=refresh_token)


@router.post("/logout", status_code=204)
def logout(data: RefreshRequest, db: DBSession):
    revoke_refresh_token(db, data.refresh_token)

    return Response(status_code=204)


@router.post("/logout-all", status_code=204)
def logout_all(user: CurrentUser, db: DBSession):
    revoke_all_refresh_tokens(db, user.id)

    return Response(status_code=204)
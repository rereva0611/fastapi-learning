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
def login(user: UserLogin, db: DBSession):
    authenticated_user = authenticate_user(db, user.username, user.password)

    if authenticated_user is None:
        raise HTTPException(status_code=401, detail="Incorrect username or password")
    if not authenticated_user.is_active:
        raise HTTPException(status_code=403, detail="User account is inactive")

    return Token(access_token=create_access_token(authenticated_user.id))

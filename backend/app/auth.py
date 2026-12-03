import os
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Annotated

import jwt
from dotenv import load_dotenv
from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from pwdlib import PasswordHash
from pydantic import BaseModel, ConfigDict, EmailStr, Field
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.database import get_session
from app.models import User


router = APIRouter(prefix="/auth", tags=["authentication"])
password_hash = PasswordHash.recommended()
dummy_hash = password_hash.hash("unused constant for unknown accounts")
bearer = HTTPBearer(auto_error=False)
token_lifetime = timedelta(minutes=30)
DatabaseSession = Annotated[Session, Depends(get_session)]


class LoginRequest(BaseModel):
    username: str = Field(min_length=1, max_length=32)
    password: str = Field(min_length=1, max_length=128)


class Registration(LoginRequest):
    username: str = Field(min_length=3, max_length=32, pattern=r"^[A-Za-z0-9_]+$")
    email: EmailStr = Field(max_length=254)
    password: str = Field(min_length=8, max_length=128)


class UserProfile(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    username: str
    email: EmailStr
    created_at: datetime


class AccessToken(BaseModel):
    access_token: str
    token_type: str = "bearer"


def jwt_secret() -> str:
    load_dotenv(Path(__file__).resolve().parents[1] / ".env")
    secret = os.getenv("JWT_SECRET", "")
    if len(secret.encode()) < 32:
        raise RuntimeError("Set JWT_SECRET to a random secret of at least 32 bytes.")
    return secret


def unauthorized(detail: str) -> HTTPException:
    return HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail=detail,
        headers={"WWW-Authenticate": "Bearer"},
    )


@router.post("/register", status_code=status.HTTP_201_CREATED)
def register(payload: Registration, session: DatabaseSession) -> UserProfile:
    user = User(
        username=payload.username,
        email=payload.email.lower(),
        hashed_password=password_hash.hash(payload.password),
    )
    session.add(user)
    try:
        session.commit()
    except IntegrityError as exc:
        session.rollback()
        if getattr(exc.orig, "sqlstate", None) != "23505":
            raise
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Username or email is already registered.",
        ) from exc
    session.refresh(user)
    return UserProfile.model_validate(user)


@router.post("/login")
def login(payload: LoginRequest, session: DatabaseSession) -> AccessToken:
    user = session.scalar(select(User).where(User.username == payload.username))
    stored_hash = user.hashed_password if user is not None else dummy_hash
    if not password_hash.verify(payload.password, stored_hash) or user is None:
        raise unauthorized("Invalid username or password.")

    now = datetime.now(UTC)
    token = jwt.encode(
        {"sub": str(user.id), "iat": now, "exp": now + token_lifetime},
        jwt_secret(),
        algorithm="HS256",
    )
    return AccessToken(access_token=token)


def get_current_user(
    credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(bearer)],
    session: DatabaseSession,
) -> User:
    if credentials is None:
        raise unauthorized("Authentication required.")

    try:
        claims = jwt.decode(
            credentials.credentials,
            jwt_secret(),
            algorithms=["HS256"],
            options={"require": ["sub", "iat", "exp"]},
        )
        user_id = int(claims["sub"])
    except (jwt.InvalidTokenError, ValueError) as exc:
        raise unauthorized("Invalid or expired access token.") from exc

    user = session.get(User, user_id)
    if user is None:
        raise unauthorized("Invalid or expired access token.")
    return user


@router.get("/me")
def me(user: Annotated[User, Depends(get_current_user)]) -> UserProfile:
    return UserProfile.model_validate(user)

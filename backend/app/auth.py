from datetime import datetime
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Request, Response, status
from pwdlib import PasswordHash
from pydantic import BaseModel, ConfigDict, EmailStr, Field
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.auth_limits import client_address, consume_attempt
from app.auth_sessions import end_session, require_same_origin_header, session_user, start_session
from app.database import get_session
from app.models import User


router = APIRouter(prefix="/auth", tags=["authentication"])
password_hash = PasswordHash.recommended()
dummy_hash = password_hash.hash("unused constant for unknown accounts")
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


def unauthorized(detail: str) -> HTTPException:
    return HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail=detail,
        headers={"Cache-Control": "no-store"},
    )


@router.post(
    "/register", status_code=status.HTTP_201_CREATED, dependencies=[Depends(require_same_origin_header)]
)
def register(payload: Registration, request: Request, session: DatabaseSession) -> UserProfile:
    consume_attempt(session, "register-address", client_address(request), limit=5, window_seconds=3600)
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


@router.post("/login", dependencies=[Depends(require_same_origin_header)])
def login(
    payload: LoginRequest, request: Request, response: Response, session: DatabaseSession
) -> UserProfile:
    consume_attempt(session, "login-address", client_address(request), limit=30, window_seconds=60)
    consume_attempt(session, "login-username", payload.username, limit=10, window_seconds=60)
    user = session.scalar(select(User).where(User.username == payload.username))
    stored_hash = user.hashed_password if user is not None else dummy_hash
    if not password_hash.verify(payload.password, stored_hash) or user is None:
        raise unauthorized("Invalid username or password.")

    profile = UserProfile.model_validate(user)
    start_session(request, response, session, user.id)
    return profile


def get_current_user(request: Request, session: DatabaseSession) -> User:
    user = session_user(request, session)
    if user is None:
        raise unauthorized("Authentication required.")
    return user


@router.post(
    "/logout", status_code=status.HTTP_204_NO_CONTENT, dependencies=[Depends(require_same_origin_header)]
)
def logout(request: Request, response: Response, session: DatabaseSession) -> None:
    end_session(request, response, session)


@router.get("/me")
def me(response: Response, user: Annotated[User, Depends(get_current_user)]) -> UserProfile:
    response.headers["Cache-Control"] = "no-store"
    return UserProfile.model_validate(user)

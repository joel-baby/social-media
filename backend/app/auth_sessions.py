import os
from datetime import UTC, datetime, timedelta
from hashlib import sha256
from pathlib import Path
from secrets import token_urlsafe
from typing import Annotated

from dotenv import load_dotenv
from fastapi import Header, HTTPException, Request, Response, status
from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from app.models import AuthSession, User


SESSION_LIFETIME = timedelta(minutes=30)


def require_same_origin_header(
    request: Request,
    csrf_header: Annotated[
        str | None,
        Header(
            alias="X-Commonplace-CSRF",
            description="Send the value 1 for requests that change state.",
            openapi_examples={"same_origin": {"value": "1"}},
        ),
    ] = None,
) -> None:
    if (
        csrf_header != "1"
        or request.headers.get("Sec-Fetch-Site") not in {None, "same-origin"}
    ):
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Request failed cross-site protection.")


def cookie_settings() -> tuple[str, bool]:
    load_dotenv(Path(__file__).resolve().parents[1] / ".env")
    secure = os.getenv("SESSION_COOKIE_SECURE", "true").lower() != "false"
    return ("__Host-commonplace_session" if secure else "commonplace_session"), secure


def token_hash(token: str) -> str:
    return sha256(token.encode()).hexdigest()


def revoke_session(request: Request, session: Session, cookie_name: str) -> None:
    token = request.cookies.get(cookie_name)
    if token:
        session.execute(delete(AuthSession).where(AuthSession.token_hash == token_hash(token)))


def start_session(request: Request, response: Response, session: Session, user_id: int) -> None:
    cookie_name, secure = cookie_settings()
    now = datetime.now(UTC)
    token = token_urlsafe(32)
    session.execute(delete(AuthSession).where(AuthSession.expires_at <= now))
    revoke_session(request, session, cookie_name)
    session.add(AuthSession(token_hash=token_hash(token), user_id=user_id, expires_at=now + SESSION_LIFETIME))
    session.commit()
    response.headers["Cache-Control"] = "no-store"
    response.set_cookie(
        cookie_name, token, max_age=int(SESSION_LIFETIME.total_seconds()),
        httponly=True, secure=secure, samesite="lax",
    )


def end_session(request: Request, response: Response, session: Session) -> None:
    cookie_name, secure = cookie_settings()
    revoke_session(request, session, cookie_name)
    session.commit()
    response.headers["Cache-Control"] = "no-store"
    response.delete_cookie(cookie_name, httponly=True, secure=secure, samesite="lax")


def session_user(request: Request, session: Session) -> User | None:
    cookie_name, _ = cookie_settings()
    token = request.cookies.get(cookie_name)
    if not token:
        return None
    return session.scalar(
        select(User)
        .join(AuthSession, AuthSession.user_id == User.id)
        .where(AuthSession.token_hash == token_hash(token), AuthSession.expires_at > datetime.now(UTC))
    )

from datetime import UTC, datetime
from hashlib import sha256
from ipaddress import ip_address
from math import ceil
from random import randrange

from fastapi import HTTPException, Request, status
from sqlalchemy import delete
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from app.models import AuthRateBucket


def client_address(request: Request) -> str:
    if getattr(request.state, "staging_proxy_authenticated", False):
        forwarded = request.headers.get("X-Commonplace-Client-IP", "")
        try:
            address = ip_address(forwarded)
        except ValueError as exc:
            raise HTTPException(
                status.HTTP_403_FORBIDDEN, "A verified client address is required."
            ) from exc
        return str(getattr(address, "ipv4_mapped", None) or address)
    return request.client.host if request.client else "unknown"


def consume_attempt(
    session: Session, scope: str, subject: str, *, limit: int, window_seconds: int
) -> None:
    now = datetime.now(UTC)
    end = (int(now.timestamp()) // window_seconds + 1) * window_seconds
    expires_at = datetime.fromtimestamp(end, UTC)

    # Occasionally remove expired counters without a separate maintenance worker.
    if randrange(100) == 0:
        session.execute(delete(AuthRateBucket).where(AuthRateBucket.expires_at <= now))

    statement = (
        insert(AuthRateBucket)
        .values(
            scope=scope,
            subject=sha256(subject.encode()).hexdigest(),
            expires_at=expires_at,
            attempts=1,
        )
        .on_conflict_do_update(
            index_elements=["scope", "subject", "expires_at"],
            set_={"attempts": AuthRateBucket.attempts + 1},
            where=AuthRateBucket.attempts < limit,
        )
        .returning(AuthRateBucket.attempts)
    )
    attempts = session.execute(statement).scalar_one_or_none()
    session.commit()
    if attempts is None:
        retry_after = max(1, ceil((expires_at - datetime.now(UTC)).total_seconds()))
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail="Too many attempts. Try again later.",
            headers={"Retry-After": str(retry_after)},
        )

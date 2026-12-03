import os
from functools import lru_cache
from pathlib import Path

from dotenv import load_dotenv
from sqlalchemy import create_engine
from sqlalchemy.engine import Engine, URL, make_url
from sqlalchemy.orm import DeclarativeBase, Session


class Base(DeclarativeBase):
    pass


def database_url() -> URL:
    load_dotenv(Path(__file__).resolve().parents[1] / ".env")
    value = os.getenv("DATABASE_URL")
    if not value:
        raise RuntimeError("Set DATABASE_URL before connecting to PostgreSQL.")

    url = make_url(value)
    if url.drivername in {"postgres", "postgresql"}:
        return url.set(drivername="postgresql+psycopg")
    return url


@lru_cache
def database_engine() -> Engine:
    return create_engine(database_url(), pool_pre_ping=True)


def get_session():
    with Session(database_engine()) as session:
        yield session

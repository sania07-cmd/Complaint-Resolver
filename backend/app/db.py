"""Database engine and session helpers (SQLAlchemy 2.0)."""
from collections.abc import Iterator

from sqlalchemy import create_engine, text
from sqlalchemy.orm import Session, sessionmaker

from app.config import settings

engine = create_engine(settings.database_url, pool_pre_ping=True, future=True)
SessionLocal = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)


def get_db() -> Iterator[Session]:
    """Yield one request-scoped SQLAlchemy session and always close it afterward."""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def rows(db: Session, sql: str, **params) -> list[dict]:
    """Execute a parameterized query and return every row as a plain dictionary."""
    return [dict(r._mapping) for r in db.execute(text(sql), params)]


def one(db: Session, sql: str, **params) -> dict | None:
    """Return the first query result as a dictionary, or ``None`` if there is no row."""
    r = db.execute(text(sql), params).first()
    return dict(r._mapping) if r else None

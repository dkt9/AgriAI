
from collections.abc import Generator

from sqlalchemy import create_engine, text
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker

from app.core.config import settings


engine = create_engine(
    settings.DATABASE_URL,
    pool_pre_ping=True,
)

SessionLocal = sessionmaker(
    bind=engine,
    autocommit=False,
    autoflush=False,
    expire_on_commit=False,
)


class Base(DeclarativeBase):
    """Base declarative class for PostgreSQL ORM models."""


def get_db() -> Generator[Session, None, None]:
    """Yield a database session and ensure it closes after request handling."""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def check_postgres() -> bool:
    """Verify PostgreSQL connectivity."""
    with engine.connect() as connection:
        connection.execute(text("SELECT 1"))

    return True


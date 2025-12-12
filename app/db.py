"""Database configuration and session management."""

from sqlalchemy import create_engine
from sqlalchemy.orm import declarative_base, sessionmaker
from sqlalchemy.pool import NullPool

from app.config import get_settings

settings = get_settings()

# Create engine with appropriate pool settings for async compatibility
engine = create_engine(
    settings.DATABASE_URL,
    echo=settings.DEBUG,
    poolclass=NullPool,  # Avoid connection pooling issues in serverless/async contexts
)

# Create session factory
SessionLocal = sessionmaker(
    autocommit=False,
    autoflush=False,
    bind=engine,
)

# Base class for ORM models
Base = declarative_base()


def get_db():
    """
    FastAPI dependency to get a database session.

    Yields:
        Session: SQLAlchemy session for a single request.
    """
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


from sqlalchemy import create_engine, text
from sqlalchemy.orm import declarative_base, sessionmaker

from app.core.config import get_settings


# Load application configuration
settings = get_settings()


# Create PostgreSQL connection engine
engine = create_engine(
    settings.postgres_url,
    pool_pre_ping=True,
    echo=False,
)


# Create database session factory
SessionLocal = sessionmaker(
    bind=engine,
    autoflush=False,
    autocommit=False,
)


# Base class for all SQLAlchemy models
Base = declarative_base()


def get_db():
    """
    Provide a database session to application components.
    Always close the session after use.
    """
    db = SessionLocal()

    try:
        yield db
    finally:
        db.close()


def test_postgres_connection() -> bool:
    """
    Verify that the application can communicate with PostgreSQL.
    """
    try:
        with engine.connect() as connection:
            connection.execute(text("SELECT 1"))

        return True

    except Exception as exc:
        print(f"PostgreSQL connection failed: {exc}")
        return False

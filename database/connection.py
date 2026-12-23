import os

from sqlalchemy import create_engine, event
from sqlalchemy.orm import DeclarativeBase, sessionmaker

from services.settings import DB_WAIT, DEMO_MODE, ROOT

# Establish the project directory
BASE_DIR = ROOT

# Create the data directory
DATA_DIR = BASE_DIR / "data"
if not DEMO_MODE:
    DATA_DIR.mkdir(exist_ok=True)

# Configure the database URL
DATABASE_URL = "sqlite:///:memory:" if DEMO_MODE else os.getenv("DATABASE_URL") or (
    f"sqlite:///{DATA_DIR / 'biosearch.db'}"
)

# Create the database engine
engine = create_engine(DATABASE_URL, pool_pre_ping=True, hide_parameters=True)

if engine.dialect.name == "sqlite":

    @event.listens_for(engine, "connect")
    def enable_foreign_keys(dbapi_connection, connection_record):

        cursor = dbapi_connection.cursor()
        cursor.execute("PRAGMA foreign_keys=ON")
        cursor.execute(f"PRAGMA busy_timeout={DB_WAIT * 1000}")
        cursor.close()

# Create database sessions
SessionLocal = sessionmaker(bind=engine)


class Base(DeclarativeBase):
    pass


def init_db():
    """Create database tables."""

    from database import models

    Base.metadata.create_all(bind=engine)


class VisitorSessions:
    """Resolve the current visitor at call time, never in a cached module global."""

    def __call__(self):
        from demo import workspace
        return workspace()()

    def begin(self):
        from demo import workspace
        return workspace().begin()


if DEMO_MODE:
    SessionLocal = VisitorSessions()

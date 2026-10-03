from collections.abc import Generator
import os
from pathlib import Path

from sqlalchemy import create_engine
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker


PROJECT_ROOT = Path(__file__).resolve().parents[2]
DATABASE_PATH = Path(os.getenv(
    "RECALLTRACE_DATABASE_PATH", str(PROJECT_ROOT / "data" / "recalltrace.db")
)).expanduser().resolve()
DATABASE_URL = f"sqlite:///{DATABASE_PATH.as_posix()}"


class Base(DeclarativeBase):
    """Base class inherited by all database tables."""


engine = create_engine(
    DATABASE_URL,
    connect_args={"check_same_thread": False},
)

SessionLocal = sessionmaker(
    bind=engine,
    autoflush=False,
    expire_on_commit=False,
)


def get_database_session() -> Generator[Session, None, None]:
    """Provide one database session and close it after use."""

    with SessionLocal() as session:
        yield session

def initialize_database() -> None:
    """Create all registered database tables."""

    from recalltrace.context.tables import (
        ConversationMessageRow,
        ConversationSessionRow,
        SummaryVersionRow,
    )
    from recalltrace.memory.table import MemoryVersionRow
    from recalltrace.memory.proposal_tables import MemoryProposalAuditRow, MemoryProposalRow

    # Importing the models registers their tables with Base.
    _ = (
        MemoryVersionRow,
        MemoryProposalRow,
        MemoryProposalAuditRow,
        ConversationSessionRow,
        ConversationMessageRow,
        SummaryVersionRow,
    )

    DATABASE_PATH.parent.mkdir(
        parents=True,
        exist_ok=True,
    )

    from recalltrace.migrations import migrate_database
    migrate_database(engine)

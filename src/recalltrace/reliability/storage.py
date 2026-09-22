from typing import TypeVar

from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session


RowType = TypeVar("RowType")


class MemoryStorageUnavailableError(RuntimeError):
    """Raised when a database operation cannot complete."""


def save_memory_row(
    session: Session,
    row: RowType,
) -> RowType:
    """Save one row or roll back the complete transaction."""

    try:
        session.add(row)
        session.flush()
        session.commit()
    except SQLAlchemyError as error:
        try:
            session.rollback()
        except SQLAlchemyError:
            pass

        raise MemoryStorageUnavailableError(
            "Memory storage is temporarily unavailable."
        ) from error

    return row
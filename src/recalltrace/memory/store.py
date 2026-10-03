from sqlalchemy import select
from sqlalchemy.orm import Session

from recalltrace.reliability.storage import save_memory_row
from recalltrace.memory.table import MemoryVersionRow
from recalltrace.memory.metadata import MemoryMetadata, metadata_json


VALID_BRANCHES = {"active", "candidate"}


class InvalidMemoryBranchError(ValueError):
    """Raised when an unsupported memory branch is requested."""


class MemoryAlreadyExistsError(ValueError):
    """Raised when adding a memory that already exists on a branch."""


class MemoryNotFoundError(ValueError):
    """Raised when a requested usable memory does not exist."""


def _validate_branch(branch: str) -> None:
    if branch not in VALID_BRANCHES:
        raise InvalidMemoryBranchError(
            f"Invalid branch '{branch}'. "
            f"Expected one of: {sorted(VALID_BRANCHES)}"
        )


def get_latest_memory_version(
    session: Session,
    memory_id: str,
    branch: str = "active",
) -> MemoryVersionRow | None:
    """Return the newest version, including a deletion tombstone."""

    _validate_branch(branch)

    statement = (
        select(MemoryVersionRow)
        .where(
            MemoryVersionRow.memory_id == memory_id,
            MemoryVersionRow.branch == branch,
        )
        .order_by(MemoryVersionRow.version.desc())
        .limit(1)
    )

    return session.scalar(statement)


def get_current_memory(
    session: Session,
    memory_id: str,
    branch: str = "active",
) -> MemoryVersionRow | None:
    """Return the current usable memory unless it is deleted."""

    latest = get_latest_memory_version(
        session=session,
        memory_id=memory_id,
        branch=branch,
    )

    if latest is None or latest.is_deleted:
        return None

    return latest


def get_memory_history(
    session: Session,
    memory_id: str,
    branch: str = "active",
) -> list[MemoryVersionRow]:
    """Return every version in oldest-first order."""

    _validate_branch(branch)

    statement = (
        select(MemoryVersionRow)
        .where(
            MemoryVersionRow.memory_id == memory_id,
            MemoryVersionRow.branch == branch,
        )
        .order_by(MemoryVersionRow.version.asc())
    )

    return list(session.scalars(statement).all())


def add_memory(
    session: Session,
    *,
    memory_id: str,
    content: str,
    memory_type: str,
    source: str,
    branch: str = "active",
    metadata: MemoryMetadata | dict | None = None,
) -> MemoryVersionRow:
    """Add the first version of a memory to one branch."""

    _validate_branch(branch)

    if not memory_id.strip():
        raise ValueError("memory_id cannot be empty")

    if not content.strip():
        raise ValueError("content cannot be empty")

    if not memory_type.strip():
        raise ValueError("memory_type cannot be empty")

    if not source.strip():
        raise ValueError("source cannot be empty")

    existing = get_latest_memory_version(
        session=session,
        memory_id=memory_id,
        branch=branch,
    )

    if existing is not None:
        raise MemoryAlreadyExistsError(
            f"Memory '{memory_id}' already exists on branch '{branch}'."
        )

    row = MemoryVersionRow(
        memory_id=memory_id,
        branch=branch,
        version=1,
        content=content,
        memory_type=memory_type,
        source=source,
        operation="add",
        is_deleted=False,
        parent_id=None,
        metadata_json=metadata_json(metadata),
    )

    return save_memory_row(session, row)


def update_memory(
    session: Session,
    *,
    memory_id: str,
    content: str,
    source: str,
    branch: str = "active",
    memory_type: str | None = None,
    metadata: MemoryMetadata | dict | None = None,
) -> MemoryVersionRow:
    """Create a new version without changing the previous version."""

    _validate_branch(branch)

    if not content.strip():
        raise ValueError("content cannot be empty")

    if not source.strip():
        raise ValueError("source cannot be empty")

    latest = get_latest_memory_version(
        session=session,
        memory_id=memory_id,
        branch=branch,
    )

    if latest is None or latest.is_deleted:
        raise MemoryNotFoundError(
            f"Memory '{memory_id}' does not exist on branch '{branch}'."
        )

    row = MemoryVersionRow(
        memory_id=memory_id,
        branch=branch,
        version=latest.version + 1,
        content=content,
        memory_type=memory_type or latest.memory_type,
        source=source,
        operation="update",
        is_deleted=False,
        parent_id=latest.id,
        metadata_json=latest.metadata_json if metadata is None else metadata_json(metadata),
    )

    return save_memory_row(session, row)


def delete_memory(
    session: Session,
    *,
    memory_id: str,
    source: str,
    branch: str = "active",
) -> MemoryVersionRow:
    """Create a deletion tombstone while preserving older versions."""

    _validate_branch(branch)

    if not source.strip():
        raise ValueError("source cannot be empty")

    latest = get_latest_memory_version(
        session=session,
        memory_id=memory_id,
        branch=branch,
    )

    if latest is None or latest.is_deleted:
        raise MemoryNotFoundError(
            f"Memory '{memory_id}' does not exist on branch '{branch}'."
        )

    tombstone = MemoryVersionRow(
        memory_id=memory_id,
        branch=branch,
        version=latest.version + 1,
        content=latest.content,
        memory_type=latest.memory_type,
        source=source,
        operation="delete",
        is_deleted=True,
        parent_id=latest.id,
        metadata_json=latest.metadata_json,
    )

    return save_memory_row(session, tombstone)


def list_current_memories(
    session: Session,
    branch: str = "active",
) -> list[MemoryVersionRow]:
    """Return the newest usable version of every memory on a branch."""

    _validate_branch(branch)

    statement = (
        select(MemoryVersionRow)
        .where(MemoryVersionRow.branch == branch)
        .order_by(
            MemoryVersionRow.memory_id.asc(),
            MemoryVersionRow.version.desc(),
        )
    )

    rows = session.scalars(statement).all()
    latest_by_memory: dict[str, MemoryVersionRow] = {}

    for row in rows:
        if row.memory_id not in latest_by_memory:
            latest_by_memory[row.memory_id] = row

    return [
        row
        for row in latest_by_memory.values()
        if not row.is_deleted
    ]

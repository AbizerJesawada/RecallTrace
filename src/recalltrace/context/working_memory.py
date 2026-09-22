from collections.abc import Sequence
from dataclasses import dataclass
from datetime import datetime, timezone
from threading import RLock
from uuid import uuid4


VALID_ROLES = {
    "system",
    "user",
    "assistant",
    "tool",
}


class InvalidWorkingMemoryError(ValueError):
    """Raised when working-memory input is invalid."""


class WorkingMemoryCapacityError(RuntimeError):
    """Raised before working memory exceeds its safe capacity."""


class WorkingMemoryConflictError(RuntimeError):
    """Raised when context changed before replacement."""


@dataclass(frozen=True, slots=True)
class WorkingMemoryItem:
    """One immutable item held during a task or conversation."""

    item_id: str
    session_id: str
    role: str
    content: str
    created_at: datetime


@dataclass(frozen=True, slots=True)
class WorkingMemoryUsage:
    """Current capacity usage for one session."""

    item_count: int
    character_count: int
    maximum_items: int
    maximum_characters: int


@dataclass(frozen=True, slots=True)
class WorkingMemoryReplacement:
    """Result of atomically replacing session items."""

    summary_item: WorkingMemoryItem
    removed_item_count: int


class WorkingMemoryStore:
    """Temporary, session-isolated memory stored in RAM."""

    def __init__(
        self,
        *,
        maximum_items: int = 20,
        maximum_characters: int = 8_000,
    ) -> None:
        if maximum_items < 1:
            raise ValueError(
                "maximum_items must be at least 1"
            )

        if maximum_characters < 1:
            raise ValueError(
                "maximum_characters must be at least 1"
            )

        self.maximum_items = maximum_items
        self.maximum_characters = maximum_characters
        self._sessions: dict[
            str,
            list[WorkingMemoryItem],
        ] = {}
        self._lock = RLock()

    def add_item(
        self,
        *,
        session_id: str,
        role: str,
        content: str,
    ) -> WorkingMemoryItem:
        clean_session_id = session_id.strip()
        clean_role = role.strip().lower()
        clean_content = content.strip()

        if not clean_session_id:
            raise InvalidWorkingMemoryError(
                "session_id cannot be empty"
            )

        if clean_role not in VALID_ROLES:
            raise InvalidWorkingMemoryError(
                f"Invalid role '{role}'. "
                f"Expected one of: {sorted(VALID_ROLES)}"
            )

        if not clean_content:
            raise InvalidWorkingMemoryError(
                "content cannot be empty"
            )

        with self._lock:
            items = self._sessions.setdefault(
                clean_session_id,
                [],
            )

            character_count = sum(
                len(item.content)
                for item in items
            )

            if len(items) >= self.maximum_items:
                raise WorkingMemoryCapacityError(
                    "Working memory item limit reached."
                )

            if (
                character_count + len(clean_content)
                > self.maximum_characters
            ):
                raise WorkingMemoryCapacityError(
                    "Working memory character limit reached."
                )

            item = WorkingMemoryItem(
                item_id=str(uuid4()),
                session_id=clean_session_id,
                role=clean_role,
                content=clean_content,
                created_at=datetime.now(timezone.utc),
            )

            items.append(item)

            return item

    def replace_session_with_item(
        self,
        *,
        session_id: str,
        role: str,
        content: str,
        expected_item_ids: Sequence[str],
    ) -> WorkingMemoryReplacement:
        """Atomically replace a session with one validated item."""

        clean_session_id = session_id.strip()
        clean_role = role.strip().lower()
        clean_content = content.strip()

        if not clean_session_id:
            raise InvalidWorkingMemoryError(
                "session_id cannot be empty"
            )

        if clean_role not in VALID_ROLES:
            raise InvalidWorkingMemoryError(
                f"Invalid role '{role}'. "
                f"Expected one of: {sorted(VALID_ROLES)}"
            )

        if not clean_content:
            raise InvalidWorkingMemoryError(
                "content cannot be empty"
            )

        if len(clean_content) > self.maximum_characters:
            raise WorkingMemoryCapacityError(
                "Replacement exceeds the character limit."
            )

        with self._lock:
            current_items = self._sessions.get(
                clean_session_id,
                [],
            )

            current_item_ids = tuple(
                item.item_id
                for item in current_items
            )

            if current_item_ids != tuple(expected_item_ids):
                raise WorkingMemoryConflictError(
                    "Working memory changed after the "
                    "summary proposal was created."
                )

            summary_item = WorkingMemoryItem(
                item_id=str(uuid4()),
                session_id=clean_session_id,
                role=clean_role,
                content=clean_content,
                created_at=datetime.now(timezone.utc),
            )

            removed_item_count = len(current_items)

            self._sessions[clean_session_id] = [
                summary_item
            ]

            return WorkingMemoryReplacement(
                summary_item=summary_item,
                removed_item_count=removed_item_count,
            )

    def replace_prefix_with_summary(
        self,
        *,
        session_id: str,
        content: str,
        summarized_item_ids: Sequence[str],
        recent_item_ids: Sequence[str],
    ) -> WorkingMemoryReplacement:
        """Replace older items while preserving recent items."""

        clean_session_id = session_id.strip()
        clean_content = content.strip()

        if not clean_session_id:
            raise InvalidWorkingMemoryError(
                "session_id cannot be empty"
            )

        if not clean_content:
            raise InvalidWorkingMemoryError(
                "summary content cannot be empty"
            )

        if not summarized_item_ids:
            raise InvalidWorkingMemoryError(
                "summarized_item_ids cannot be empty"
            )

        with self._lock:
            current_items = self._sessions.get(
                clean_session_id,
                [],
            )

            current_item_ids = tuple(
                item.item_id
                for item in current_items
            )

            expected_item_ids = (
                tuple(summarized_item_ids)
                + tuple(recent_item_ids)
            )

            if current_item_ids != expected_item_ids:
                raise WorkingMemoryConflictError(
                    "Working memory changed before the "
                    "rolling summary was applied."
                )

            recent_items = current_items[
                len(summarized_item_ids):
            ]

            final_character_count = (
                len(clean_content)
                + sum(
                    len(item.content)
                    for item in recent_items
                )
            )

            if final_character_count > self.maximum_characters:
                raise WorkingMemoryCapacityError(
                    "Rolling summary exceeds the "
                    "character limit."
                )

            if len(recent_items) + 1 > self.maximum_items:
                raise WorkingMemoryCapacityError(
                    "Rolling summary exceeds the item limit."
                )

            summary_item = WorkingMemoryItem(
                item_id=str(uuid4()),
                session_id=clean_session_id,
                role="tool",
                content=clean_content,
                created_at=datetime.now(timezone.utc),
            )

            self._sessions[clean_session_id] = [
                summary_item,
                *recent_items,
            ]

            return WorkingMemoryReplacement(
                summary_item=summary_item,
                removed_item_count=len(
                    summarized_item_ids
                ),
            )

    def get_context(
        self,
        session_id: str,
    ) -> tuple[WorkingMemoryItem, ...]:
        clean_session_id = session_id.strip()

        if not clean_session_id:
            raise InvalidWorkingMemoryError(
                "session_id cannot be empty"
            )

        with self._lock:
            return tuple(
                self._sessions.get(
                    clean_session_id,
                    [],
                )
            )

    def get_usage(
        self,
        session_id: str,
    ) -> WorkingMemoryUsage:
        items = self.get_context(session_id)

        return WorkingMemoryUsage(
            item_count=len(items),
            character_count=sum(
                len(item.content)
                for item in items
            ),
            maximum_items=self.maximum_items,
            maximum_characters=self.maximum_characters,
        )

    def clear_session(
        self,
        session_id: str,
    ) -> int:
        clean_session_id = session_id.strip()

        if not clean_session_id:
            raise InvalidWorkingMemoryError(
                "session_id cannot be empty"
            )

        with self._lock:
            removed_items = self._sessions.pop(
                clean_session_id,
                [],
            )

            return len(removed_items)


working_memory_store = WorkingMemoryStore()
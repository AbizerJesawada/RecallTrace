from collections.abc import Callable, Sequence

from sqlalchemy import delete
from sqlalchemy.orm import Session

from recalltrace.context.message_store import (
    add_message,
    get_active_messages,
    get_conversation_usage,
    load_working_memory,
    replace_active_prefix_with_summary,
)
from recalltrace.context.session_store import (
    create_conversation,
    get_conversation,
)
from recalltrace.context.summary_rollback import (
    SummaryRollbackResult,
    rollback_summary_version,
)
from recalltrace.context.tables import ConversationMessageRow
from recalltrace.context.working_memory import (
    InvalidWorkingMemoryError,
    WorkingMemoryItem,
    WorkingMemoryReplacement,
    WorkingMemoryUsage,
)


SessionFactory = Callable[[], Session]


class PersistentWorkingMemoryStore:
    """Working memory stored permanently in SQLite."""

    def __init__(
        self,
        *,
        session_factory: SessionFactory,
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

        self.session_factory = session_factory
        self.maximum_items = maximum_items
        self.maximum_characters = maximum_characters

    def add_item(
        self,
        *,
        session_id: str,
        role: str,
        content: str,
    ) -> WorkingMemoryItem:
        """Save one message and return it as working memory."""

        with self.session_factory() as database_session:
            try:
                conversation = get_conversation(
                    database_session,
                    session_id,
                )

                if conversation is None:
                    create_conversation(
                        database_session,
                        session_id=session_id,
                        maximum_items=self.maximum_items,
                        maximum_characters=(
                            self.maximum_characters
                        ),
                    )

                row = add_message(
                    database_session,
                    session_id=session_id,
                    role=role,
                    content=content,
                )

                database_session.commit()
                database_session.refresh(row)

                return WorkingMemoryItem(
                    item_id=row.item_id,
                    session_id=row.session_id,
                    role=row.role,
                    content=row.content,
                    created_at=row.created_at,
                )

            except Exception:
                database_session.rollback()
                raise

    def replace_prefix_with_summary(
        self,
        *,
        session_id: str,
        content: str,
        summarized_item_ids: Sequence[str],
        recent_item_ids: Sequence[str],
    ) -> WorkingMemoryReplacement:
        """Save an automatic summary and archive older messages."""

        with self.session_factory() as database_session:
            try:
                replacement = (
                    replace_active_prefix_with_summary(
                        database_session,
                        session_id=session_id,
                        content=content,
                        summarized_item_ids=(
                            summarized_item_ids
                        ),
                        recent_item_ids=recent_item_ids,
                        source="automatic",
                        model_name="granite4.2:8b",
                    )
                )

                database_session.commit()
                return replacement

            except Exception:
                database_session.rollback()
                raise

    def replace_session_with_item(
        self,
        *,
        session_id: str,
        role: str,
        content: str,
        expected_item_ids: Sequence[str],
    ) -> WorkingMemoryReplacement:
        """Replace all active messages with a manual summary."""

        if role.strip().lower() != "tool":
            raise InvalidWorkingMemoryError(
                "Persistent summaries must use the tool role."
            )

        with self.session_factory() as database_session:
            try:
                replacement = (
                    replace_active_prefix_with_summary(
                        database_session,
                        session_id=session_id,
                        content=content,
                        summarized_item_ids=(
                            expected_item_ids
                        ),
                        recent_item_ids=(),
                        source="manual",
                        model_name="extractive",
                    )
                )

                database_session.commit()
                return replacement

            except Exception:
                database_session.rollback()
                raise

    def rollback_summary(
        self,
        *,
        session_id: str,
        version: int,
    ) -> SummaryRollbackResult:
        """Rollback one saved summary version."""

        with self.session_factory() as database_session:
            try:
                result = rollback_summary_version(
                    database_session,
                    session_id=session_id,
                    version=version,
                )

                database_session.commit()
                return result

            except Exception:
                database_session.rollback()
                raise

    def get_context(
        self,
        session_id: str,
    ) -> tuple[WorkingMemoryItem, ...]:
        """Load active messages for one conversation."""

        with self.session_factory() as database_session:
            conversation = get_conversation(
                database_session,
                session_id,
            )

            if conversation is None:
                return ()

            return load_working_memory(
                database_session,
                session_id=session_id,
            )

    def get_usage(
        self,
        session_id: str,
    ) -> WorkingMemoryUsage:
        """Return active database-memory usage."""

        with self.session_factory() as database_session:
            conversation = get_conversation(
                database_session,
                session_id,
            )

            if conversation is None:
                return WorkingMemoryUsage(
                    item_count=0,
                    character_count=0,
                    maximum_items=self.maximum_items,
                    maximum_characters=(
                        self.maximum_characters
                    ),
                )

            return get_conversation_usage(
                database_session,
                session_id=session_id,
            )

    def clear_session(
        self,
        session_id: str,
    ) -> int:
        """Delete one conversation and all its saved messages."""

        with self.session_factory() as database_session:
            try:
                conversation = get_conversation(
                    database_session,
                    session_id,
                )

                if conversation is None:
                    return 0

                active_messages = get_active_messages(
                    database_session,
                    session_id=session_id,
                )
                removed_item_count = len(active_messages)

                database_session.execute(
                    delete(ConversationMessageRow).where(
                        ConversationMessageRow.session_id
                        == session_id
                    )
                )
                database_session.delete(conversation)
                database_session.commit()

                return removed_item_count

            except Exception:
                database_session.rollback()
                raise
from sqlalchemy.orm import Session

from recalltrace.context.tables import ConversationSessionRow


class InvalidConversationError(ValueError):
    """Raised when conversation details are invalid."""


class ConversationAlreadyExistsError(ValueError):
    """Raised when a conversation ID is already in use."""


def validate_session_id(session_id: str) -> str:
    """Return a cleaned, valid conversation ID."""

    clean_session_id = session_id.strip()

    if not clean_session_id:
        raise InvalidConversationError(
            "session_id cannot be empty"
        )

    if len(clean_session_id) > 100:
        raise InvalidConversationError(
            "session_id cannot exceed 100 characters"
        )

    return clean_session_id


def get_conversation(
    session: Session,
    session_id: str,
) -> ConversationSessionRow | None:
    """Find a conversation, or return None if it is missing."""

    clean_session_id = validate_session_id(session_id)

    return session.get(
        ConversationSessionRow,
        clean_session_id,
    )


def create_conversation(
    session: Session,
    *,
    session_id: str,
    maximum_items: int = 20,
    maximum_characters: int = 8_000,
) -> ConversationSessionRow:
    """Create a conversation inside the caller's transaction."""

    clean_session_id = validate_session_id(session_id)

    if maximum_items < 1:
        raise InvalidConversationError(
            "maximum_items must be at least 1"
        )

    if maximum_characters < 1:
        raise InvalidConversationError(
            "maximum_characters must be at least 1"
        )

    existing = get_conversation(
        session,
        clean_session_id,
    )

    if existing is not None:
        raise ConversationAlreadyExistsError(
            "A conversation with this ID already exists."
        )

    conversation = ConversationSessionRow(
        session_id=clean_session_id,
        revision=0,
        maximum_items=maximum_items,
        maximum_characters=maximum_characters,
    )

    session.add(conversation)
    session.flush()

    return conversation
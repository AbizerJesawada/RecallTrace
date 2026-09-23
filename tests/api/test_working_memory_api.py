from collections.abc import Generator

import pytest
from fastapi.testclient import TestClient

from recalltrace.main import app
from recalltrace.context.working_memory import WorkingMemoryStore
from recalltrace.api.working_memory import (
    get_working_memory_store,
    get_rolling_summary_generator,
)
from recalltrace.context.ollama_summary import (
    OllamaSummaryGenerationError,
)
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from recalltrace.context.persistent_working_memory import (
    PersistentWorkingMemoryStore,
)
from recalltrace.database import Base

@pytest.fixture
def client() -> Generator[TestClient, None, None]:
    test_store = WorkingMemoryStore(
        maximum_items=2,
        maximum_characters=100,
    )

    def override_working_memory_store() -> WorkingMemoryStore:
        return test_store

    app.dependency_overrides[get_working_memory_store] = (
        override_working_memory_store
    )

    with TestClient(app) as test_client:
        yield test_client

    app.dependency_overrides.clear()


def test_add_and_read_working_memory(
    client: TestClient,
) -> None:
    add_response = client.post(
        "/working-memory/session-101/items",
        json={
            "role": "user",
            "content": "What is the return policy?",
        },
    )

    assert add_response.status_code == 201
    assert add_response.json()["session_id"] == "session-101"
    assert add_response.json()["role"] == "user"

    read_response = client.get(
        "/working-memory/session-101",
    )

    assert read_response.status_code == 200

    body = read_response.json()

    assert len(body["items"]) == 1
    assert body["items"][0]["content"] == (
        "What is the return policy?"
    )
    assert body["usage"]["item_count"] == 1


def test_working_memory_sessions_are_isolated(
    client: TestClient,
) -> None:
    client.post(
        "/working-memory/session-101/items",
        json={
            "role": "user",
            "content": "Return-policy question",
        },
    )
    client.post(
        "/working-memory/session-202/items",
        json={
            "role": "user",
            "content": "Order-tracking question",
        },
    )

    first_response = client.get(
        "/working-memory/session-101",
    )
    second_response = client.get(
        "/working-memory/session-202",
    )

    assert first_response.json()["items"][0]["content"] == (
        "Return-policy question"
    )
    assert second_response.json()["items"][0]["content"] == (
        "Order-tracking question"
    )


def test_clear_removes_only_requested_session(
    client: TestClient,
) -> None:
    client.post(
        "/working-memory/session-101/items",
        json={
            "role": "user",
            "content": "First conversation",
        },
    )
    client.post(
        "/working-memory/session-202/items",
        json={
            "role": "user",
            "content": "Second conversation",
        },
    )

    clear_response = client.delete(
        "/working-memory/session-101",
    )

    assert clear_response.status_code == 200
    assert clear_response.json()["removed_item_count"] == 1

    first_context = client.get(
        "/working-memory/session-101",
    ).json()
    second_context = client.get(
        "/working-memory/session-202",
    ).json()

    assert first_context["items"] == []
    assert len(second_context["items"]) == 1


def test_capacity_error_preserves_existing_context(
    client: TestClient,
) -> None:
    client.post(
        "/working-memory/session-101/items",
        json={
            "role": "user",
            "content": "First item",
        },
    )
    client.post(
        "/working-memory/session-101/items",
        json={
            "role": "assistant",
            "content": "Second item",
        },
    )

    full_response = client.post(
        "/working-memory/session-101/items",
        json={
            "role": "user",
            "content": "Third item",
        },
    )

    assert full_response.status_code == 409

    context = client.get(
        "/working-memory/session-101",
    ).json()

    assert len(context["items"]) == 2
    assert context["items"][0]["content"] == "First item"
    assert context["items"][1]["content"] == "Second item"


def test_invalid_working_memory_request_returns_422(
    client: TestClient,
) -> None:
    empty_response = client.post(
        "/working-memory/session-101/items",
        json={
            "role": "user",
            "content": "   ",
        },
    )
    invalid_role_response = client.post(
        "/working-memory/session-101/items",
        json={
            "role": "unknown",
            "content": "Hello",
        },
    )

    assert empty_response.status_code == 422
    assert invalid_role_response.status_code == 422

def test_compaction_preview_does_not_change_context(
    client: TestClient,
) -> None:
    client.post(
        "/working-memory/session-101/items",
        json={
            "role": "user",
            "content": "The item is personalized and defective.",
        },
    )
    client.post(
        "/working-memory/session-101/items",
        json={
            "role": "tool",
            "content": (
                "Defective personalized items may be returned."
            ),
        },
    )

    preview_response = client.post(
        "/working-memory/session-101/compact",
        json={
            "recent_item_count": 1,
            "apply": False,
        },
    )

    assert preview_response.status_code == 200

    preview = preview_response.json()

    assert preview["applied"] is False
    assert preview["is_safe"] is True
    assert preview["original_item_count"] == 2
    assert preview["removed_item_count"] == 0

    current_context = client.get(
        "/working-memory/session-101",
    ).json()

    assert len(current_context["items"]) == 2


def test_compaction_apply_replaces_context_with_summary(
    client: TestClient,
) -> None:
    client.post(
        "/working-memory/session-101/items",
        json={
            "role": "user",
            "content": "The item is personalized and defective.",
        },
    )
    client.post(
        "/working-memory/session-101/items",
        json={
            "role": "tool",
            "content": (
                "Defective personalized items may be returned."
            ),
        },
    )

    apply_response = client.post(
        "/working-memory/session-101/compact",
        json={
            "recent_item_count": 1,
            "apply": True,
        },
    )

    assert apply_response.status_code == 200

    result = apply_response.json()

    assert result["applied"] is True
    assert result["is_safe"] is True
    assert result["removed_item_count"] == 2

    current_context = client.get(
        "/working-memory/session-101",
    ).json()

    assert len(current_context["items"]) == 1
    assert current_context["items"][0]["role"] == "tool"
    assert current_context["items"][0]["content"] == (
        result["summary_text"]
    )


def test_unhelpful_compaction_returns_conflict(
    client: TestClient,
) -> None:
    client.post(
        "/working-memory/session-101/items",
        json={
            "role": "user",
            "content": "Thanks",
        },
    )

    apply_response = client.post(
        "/working-memory/session-101/compact",
        json={
            "recent_item_count": 1,
            "apply": True,
        },
    )

    assert apply_response.status_code == 409

    current_context = client.get(
        "/working-memory/session-101",
    ).json()

    assert len(current_context["items"]) == 1
    assert current_context["items"][0]["content"] == "Thanks"

def test_api_automatically_creates_rolling_summary() -> None:
    test_store = WorkingMemoryStore()

    def fake_generator(items) -> str:
        return "Summary of the older conversation."

    app.dependency_overrides[
        get_working_memory_store
    ] = lambda: test_store

    app.dependency_overrides[
        get_rolling_summary_generator
    ] = lambda: fake_generator

    try:
        with TestClient(app) as test_client:
            for label in "abcdefghijklmno":
                response = test_client.post(
                    "/working-memory/rolling/items",
                    json={
                        "role": "user",
                        "content": (
                            f"Conversation detail {label} "
                            "with useful background information."
                        ),
                    },
                )

                assert response.status_code == 201

            context_response = test_client.get(
                "/working-memory/rolling"
            )

        context = context_response.json()

        assert len(context["items"]) == 7
        assert context["items"][0]["content"] == (
            "Summary of the older conversation."
        )
    finally:
        app.dependency_overrides.clear()


def test_api_keeps_messages_when_summary_generation_fails() -> None:
    test_store = WorkingMemoryStore()

    def failing_generator(items) -> str:
        raise OllamaSummaryGenerationError(
            "Ollama is unavailable."
        )

    app.dependency_overrides[
        get_working_memory_store
    ] = lambda: test_store

    app.dependency_overrides[
        get_rolling_summary_generator
    ] = lambda: failing_generator

    try:
        with TestClient(app) as test_client:
            for label in "abcdefghijklmno":
                response = test_client.post(
                    "/working-memory/rolling/items",
                    json={
                        "role": "user",
                        "content": (
                            f"Conversation detail {label} "
                            "with useful background information."
                        ),
                    },
                )

                assert response.status_code == 201

            context_response = test_client.get(
                "/working-memory/rolling"
            )

        context = context_response.json()

        assert len(context["items"]) == 15
        assert context["items"][-1]["content"] == (
            "Conversation detail o "
            "with useful background information."
        )
    finally:
        app.dependency_overrides.clear()

def test_api_message_survives_store_restart(
    tmp_path,
) -> None:
    database_path = tmp_path / "api-restart.db"
    database_url = f"sqlite:///{database_path.as_posix()}"

    first_engine = create_engine(
        database_url,
        connect_args={"check_same_thread": False},
    )
    Base.metadata.create_all(first_engine)

    first_session_factory = sessionmaker(
        bind=first_engine,
        expire_on_commit=False,
    )
    first_store = PersistentWorkingMemoryStore(
        session_factory=first_session_factory,
    )

    app.dependency_overrides[
        get_working_memory_store
    ] = lambda: first_store

    app.dependency_overrides[
        get_rolling_summary_generator
    ] = lambda: (
        lambda items: "Test summary."
    )

    try:
        with TestClient(app) as first_client:
            response = first_client.post(
                "/working-memory/restart-chat/items",
                json={
                    "role": "user",
                    "content": "Remember this after restart.",
                },
            )

            assert response.status_code == 201
    finally:
        first_engine.dispose()

    second_engine = create_engine(
        database_url,
        connect_args={"check_same_thread": False},
    )

    second_session_factory = sessionmaker(
        bind=second_engine,
        expire_on_commit=False,
    )
    second_store = PersistentWorkingMemoryStore(
        session_factory=second_session_factory,
    )

    app.dependency_overrides[
        get_working_memory_store
    ] = lambda: second_store

    try:
        with TestClient(app) as second_client:
            response = second_client.get(
                "/working-memory/restart-chat"
            )

        assert response.status_code == 200

        body = response.json()

        assert len(body["items"]) == 1
        assert body["items"][0]["content"] == (
            "Remember this after restart."
        )
    finally:
        app.dependency_overrides.clear()
        second_engine.dispose()

def test_summary_history_messages_and_rollback_api(
    tmp_path,
) -> None:
    database_path = tmp_path / "summary-api.db"
    database_url = (
        f"sqlite:///{database_path.as_posix()}"
    )

    engine = create_engine(
        database_url,
        connect_args={"check_same_thread": False},
    )
    Base.metadata.create_all(engine)

    session_factory = sessionmaker(
        bind=engine,
        expire_on_commit=False,
    )
    store = PersistentWorkingMemoryStore(
        session_factory=session_factory,
    )

    original_items = [
        store.add_item(
            session_id="summary-chat",
            role="user",
            content=f"Conversation message {number}",
        )
        for number in range(1, 5)
    ]

    old_items = original_items[:2]
    recent_items = original_items[2:]

    replacement = store.replace_prefix_with_summary(
        session_id="summary-chat",
        content="Summary of the first two messages.",
        summarized_item_ids=[
            item.item_id
            for item in old_items
        ],
        recent_item_ids=[
            item.item_id
            for item in recent_items
        ],
    )

    app.dependency_overrides[
        get_working_memory_store
    ] = lambda: store

    try:
        with TestClient(app) as test_client:
            history_response = test_client.get(
                "/working-memory/"
                "summary-chat/summaries"
            )

            assert history_response.status_code == 200

            history = history_response.json()

            assert len(history["summaries"]) == 1
            assert history["summaries"][0]["version"] == 1
            assert (
                history["summaries"][0]["source"]
                == "automatic"
            )
            assert (
                history["summaries"][0]["summary_item_id"]
                == replacement.summary_item.item_id
            )

            messages_response = test_client.get(
                "/working-memory/"
                "summary-chat/summaries/1/messages"
            )

            assert messages_response.status_code == 200

            archived = messages_response.json()

            assert len(archived["messages"]) == 2
            assert [
                message["item_id"]
                for message in archived["messages"]
            ] == [
                item.item_id
                for item in old_items
            ]

            rollback_response = test_client.post(
                "/working-memory/"
                "summary-chat/summaries/1/rollback"
            )

            assert rollback_response.status_code == 200

            rollback = rollback_response.json()

            assert rollback["version"] == 1
            assert rollback["restored_item_count"] == 2

            context_response = test_client.get(
                "/working-memory/summary-chat"
            )

            assert context_response.status_code == 200

            context = context_response.json()

            assert len(context["items"]) == 4
            assert [
                item["item_id"]
                for item in context["items"]
            ] == [
                item.item_id
                for item in original_items
            ]

            updated_history_response = test_client.get(
                "/working-memory/"
                "summary-chat/summaries"
            )

            updated_history = (
                updated_history_response.json()
            )

            assert (
                updated_history["summaries"][0][
                    "is_rolled_back"
                ]
                is True
            )

            second_rollback_response = test_client.post(
                "/working-memory/"
                "summary-chat/summaries/1/rollback"
            )

            assert second_rollback_response.status_code == 409

    finally:
        app.dependency_overrides.clear()
        engine.dispose()
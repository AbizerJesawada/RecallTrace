from datetime import date

from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

from recalltrace.api.agent import get_agent_planner, get_agent_answerer
from recalltrace.database import Base, get_database_session
from recalltrace.decision.memory_agent import AgentAction
from recalltrace.decision.task_models import TaskResult, TaskStatus
from recalltrace.main import app
from recalltrace.memory.store import add_memory


class Planner:
    def choose(self, state, remaining_seconds):
        return AgentAction(tool="retrieve", query="delivery date") if not state["observations"] else AgentAction(tool="answer")


class Answerer:
    def evaluate(self, request):
        item = request.evidence[0]
        return TaskResult(request.task_id, TaskStatus.ANSWERED, "2026-09-05", "From visible note",
                          (item.evidence_id,), (), "synthetic")


def test_agent_api_returns_real_retrieval_trace_without_writes():
    engine = create_engine("sqlite://", poolclass=StaticPool, connect_args={"check_same_thread": False})
    Base.metadata.create_all(engine)
    factory = sessionmaker(engine, expire_on_commit=False)
    with factory() as session:
        add_memory(session, memory_id="delivery", content="ORDER-003 delivery date 2026-09-05",
                   memory_type="fact", source="fixture", metadata={"subject": "ORDER-003"})
    def database():
        with factory() as session:
            yield session
    app.dependency_overrides[get_database_session] = database
    app.dependency_overrides[get_agent_planner] = lambda: Planner()
    app.dependency_overrides[get_agent_answerer] = lambda: Answerer()
    try:
        with TestClient(app) as client:
            response = client.post("/agent/run", json={"question": "What is the delivery date?",
                "subject": "ORDER-003", "session_id": "new-session", "as_of": "2026-09-25"})
            assert response.status_code == 200
            value = response.json()
            assert value["result"]["answer"] == "2026-09-05"
            assert value["trace"][0]["retrieval"]["evidence"][0]["version"] == 1
            assert value["active_memory_writes"] == 0
            other = client.post("/agent/retrieve", json={"query": "delivery date", "subject": "ORDER-002",
                "as_of": "2026-09-25"})
            assert other.status_code == 200
            assert other.json()["evidence"] == []
    finally:
        app.dependency_overrides.clear()
        engine.dispose()

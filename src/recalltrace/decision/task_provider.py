from typing import Protocol

from recalltrace.decision.task_models import TaskRequest, TaskResult


class TaskProviderError(RuntimeError):
    """A task provider could not return a usable answer."""


class TaskProvider(Protocol):
    def evaluate(self, request: TaskRequest) -> TaskResult: ...

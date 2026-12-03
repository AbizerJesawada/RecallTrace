"""Load validated RecallTrace scenarios from JSON fixtures."""

import os
from pathlib import Path

from pydantic import ValidationError

from recalltrace.scenarios.models import (
    ScenarioFixture,
    ScenarioSummary,
    ScenarioView,
)


SCENARIO_DIRECTORY = Path(
    os.getenv(
        "RECALLTRACE_SCENARIO_DIRECTORY",
        str(Path(__file__).resolve().parents[3] / "data" / "scenarios"),
    )
).expanduser()


class ScenarioLoadError(ValueError):
    """Raised when scenario fixtures cannot be loaded safely."""


class ScenarioNotFoundError(LookupError):
    """Raised when a requested scenario does not exist."""


def load_scenarios(
    directory: Path = SCENARIO_DIRECTORY,
) -> list[ScenarioFixture]:
    """Load and validate every JSON scenario fixture."""

    files = sorted(directory.glob("*.json"))

    if not files:
        raise ScenarioLoadError(
            f"No scenario files found in {directory}"
        )

    scenarios: list[ScenarioFixture] = []

    for path in files:
        try:
            text = path.read_text(encoding="utf-8")
            scenario = ScenarioFixture.model_validate_json(text)
        except (OSError, ValidationError) as error:
            raise ScenarioLoadError(
                f"Invalid scenario file {path.name}: {error}"
            ) from error

        scenarios.append(scenario)

    scenario_ids = [scenario.scenario_id for scenario in scenarios]

    if len(scenario_ids) != len(set(scenario_ids)):
        raise ScenarioLoadError("Duplicate scenario ID")

    return scenarios


def list_scenario_summaries() -> list[ScenarioSummary]:
    """Return small public summaries of available scenarios."""

    return [
        ScenarioSummary(
            scenario_id=scenario.scenario_id,
            title=scenario.title,
            description=scenario.description,
        )
        for scenario in load_scenarios()
    ]


def get_scenario_view(scenario_id: str) -> ScenarioView:
    """Return the safe agent view for one scenario."""

    for scenario in load_scenarios():
        if scenario.scenario_id == scenario_id:
            return scenario.agent_view()

    raise ScenarioNotFoundError(
        f"Unknown scenario: {scenario_id}"
    )

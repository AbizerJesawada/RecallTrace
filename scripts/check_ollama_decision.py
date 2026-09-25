from recalltrace.decision.ollama_provider import (
    OllamaDecisionError,
    OllamaDecisionProvider,
)
from recalltrace.decision.runner import run_scenario_decision


def main() -> int:
    try:
        result = run_scenario_decision(
            scenario_id="lost-exception",
            provider=OllamaDecisionProvider(),
        )
    except OllamaDecisionError as error:
        print(f"Decision failed: {error}")
        return 1

    print(f"Decision: {result.outcome.value}")
    print(f"Reason: {result.reason}")
    print(f"Evidence used: {result.used_evidence_ids}")
    print(f"Missing information: {result.missing_information}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
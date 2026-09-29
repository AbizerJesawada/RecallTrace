from ollama import Client

from recalltrace.decision.ai_preservation_runner import (
    run_ai_preservation_test,
)
from recalltrace.decision.ollama_provider import (
    OllamaDecisionProvider,
)


class DebugClient(Client):
    def chat(self, **kwargs):
        response = super().chat(**kwargs)

        # Use this diagnostic output only with synthetic demo data.
        print("\nNOTE CARD:")
        print(kwargs["messages"][1]["content"])
        print("RAW OLLAMA ANSWER:")
        print(response.message.content)

        return response


def show_attempt(label, attempt) -> None:
    if attempt.result is None:
        print(f"{label}: failed — {attempt.error}")
    else:
        print(f"{label}: {attempt.result.outcome.value}")
        print(f"Missing information: {attempt.result.missing_information}")


def main() -> None:
    report = run_ai_preservation_test(
        scenario_id="outdated-context",
        provider=OllamaDecisionProvider(
            model="qwen3.5:4b",
            client=DebugClient(),
        ),
    )

    print("\nRESULTS:")
    show_attempt("Before update", report.comparison.baseline)
    show_attempt("After update", report.comparison.candidate)
    print(f"Assessment: {report.assessment}")


if __name__ == "__main__":
    main()
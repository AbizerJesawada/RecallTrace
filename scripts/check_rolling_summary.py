from time import perf_counter

from recalltrace.context.ollama_summary import (
    OllamaSummaryGenerator,
)
from recalltrace.context.rolling_summary import (
    RollingSummaryPolicy,
    apply_rolling_summary_if_needed,
)
from recalltrace.context.working_memory import (
    WorkingMemoryStore,
)


def main() -> int:
    store = WorkingMemoryStore()

    messages = [
        "DemoMart allows normal products to be returned within 30 days.",
        "Personalized products are normally not returnable.",
        "Damaged personalized products are an exception.",
        "The customer greeted the support agent politely.",
        "The agent acknowledged the customer and offered assistance.",
        "They briefly discussed available gift wrapping colors.",
        "The customer mentioned enjoying the online shopping experience.",
        "The agent thanked the customer for the positive feedback.",
        "They continued with some general conversation about the shop.",
        "Order 101 contains a personalized coffee mug.",
        "The customer reported that the mug arrived cracked.",
        "The customer provided photograph evidence of the damage.",
        "The order was delivered five days ago.",
        "The customer requested a replacement instead of a refund.",
        "The agent must use the damaged-item exception.",
]

    for message in messages:
        store.add_item(
            session_id="summary-demo",
            role="user",
            content=message,
        )

    before = store.get_usage("summary-demo")
    started_at = perf_counter()

    result = apply_rolling_summary_if_needed(
        store=store,
        session_id="summary-demo",
        policy=RollingSummaryPolicy(),
        summary_generator=OllamaSummaryGenerator(),
    )

    elapsed_seconds = perf_counter() - started_at
    after = store.get_usage("summary-demo")
    context = store.get_context("summary-demo")

    print(f"Summary applied: {result.summary_applied}")
    print(
        f"Messages before: {before.item_count}"
    )
    print(
        f"Messages after: {after.item_count}"
    )
    print(
        f"Characters before: {before.character_count}"
    )
    print(
        f"Characters after: {after.character_count}"
    )
    print(
        f"Summarized messages: "
        f"{result.summarized_item_count}"
    )
    print(
        f"Preserved recent messages: "
        f"{result.preserved_item_count}"
    )
    print(f"Elapsed seconds: {elapsed_seconds:.2f}")
    print("\nGenerated summary:")
    print(context[0].content)

    if not result.summary_applied:
        print("\nRESULT: FAIL")
        return 1

    if after.item_count >= before.item_count:
        print("\nRESULT: FAIL")
        return 1

    print("\nRESULT: PASS")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
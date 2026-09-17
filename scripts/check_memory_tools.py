"""Test the model's ability to select RecallTrace memory tools."""

from time import perf_counter

from ollama import chat


MODEL = "granite4.2:8b"


def add_memory(content: str, source_id: str) -> str:
    """Add information to long-term memory.

    Args:
        content: Information to remember.
        source_id: ID of the source containing the information.
    """
    return "simulated"


def update_memory(memory_id: str, content: str, reason: str) -> str:
    """Update an existing long-term memory.

    Args:
        memory_id: ID of the memory to update.
        content: Corrected memory content.
        reason: Reason for changing the memory.
    """
    return "simulated"


def delete_memory(memory_id: str, reason: str) -> str:
    """Delete an existing long-term memory.

    Args:
        memory_id: ID of the memory to delete.
        reason: Reason for deleting the memory.
    """
    return "simulated"


def retrieve_memory(query: str, limit: int) -> str:
    """Search long-term memory.

    Args:
        query: Information to search for.
        limit: Maximum number of results.
    """
    return "simulated"


def summarize_context(message_ids: list[str], max_words: int) -> str:
    """Summarize selected short-term context messages.

    Args:
        message_ids: IDs of messages to summarize.
        max_words: Maximum number of words in the summary.
    """
    return "simulated"


def filter_context(message_ids: list[str], criterion: str) -> str:
    """Remove irrelevant messages from short-term context.

    Args:
        message_ids: IDs of messages to inspect.
        criterion: Rule used to identify irrelevant messages.
    """
    return "simulated"


TOOLS = [
    add_memory,
    update_memory,
    delete_memory,
    retrieve_memory,
    summarize_context,
    filter_context,
]

CASES = [
    (
        "Add the text 'Policy V2 allows 30 days' using source "
        "'POLICY-V2'. Make exactly one tool call.",
        "add_memory",
        {
            "content": "Policy V2 allows 30 days",
            "source_id": "POLICY-V2",
        },
    ),
    (
        "Update memory 'MEM-001' with text 'Policy V2 allows 30 days'. "
        "Use reason 'Outdated window'. Make exactly one tool call.",
        "update_memory",
        {
            "memory_id": "MEM-001",
            "content": "Policy V2 allows 30 days",
            "reason": "Outdated window",
        },
    ),
    (
        "Delete memory 'MEM-002' because it is a 'Duplicate record'. "
        "Make exactly one tool call.",
        "delete_memory",
        {
            "memory_id": "MEM-002",
            "reason": "Duplicate record",
        },
    ),
    (
        "Search memory for 'personalized return policy' and return "
        "at most 2 results. Make exactly one tool call.",
        "retrieve_memory",
        {
            "query": "personalized return policy",
            "limit": 2,
        },
    ),
    (
        "Summarize messages 'MSG-001' and 'MSG-002' in at most "
        "40 words. Make exactly one tool call.",
        "summarize_context",
        {
            "message_ids": ["MSG-001", "MSG-002"],
            "max_words": 40,
        },
    ),
    (
        "Filter messages 'MSG-003' and 'MSG-004' using criterion "
        "'irrelevant to return eligibility'. Make exactly one tool call.",
        "filter_context",
        {
            "message_ids": ["MSG-003", "MSG-004"],
            "criterion": "irrelevant to return eligibility",
        },
    ),
]


def run_case(prompt: str, expected_tool: str, expected_args: dict) -> bool:
    """Run one tool-selection case."""

    started = perf_counter()

    response = chat(
        model=MODEL,
        messages=[
            {
                "role": "system",
                "content": (
                    "You are RecallTrace. Follow the request exactly. "
                    "Use one supplied tool and do not invent its result."
                ),
            },
            {"role": "user", "content": prompt},
        ],
        tools=TOOLS,
        options={"temperature": 0, "num_ctx": 4096},
    )

    elapsed = perf_counter() - started
    calls = response.message.tool_calls or []

    if len(calls) != 1:
        print(f"FAIL {expected_tool}: received {len(calls)} tool calls")
        return False

    call = calls[0]
    actual_tool = call.function.name
    actual_args = dict(call.function.arguments)

    passed = (
        actual_tool == expected_tool
        and actual_args == expected_args
    )

    result = "PASS" if passed else "FAIL"
    print(f"{result} {expected_tool} ({elapsed:.2f} seconds)")

    if not passed:
        print(f"  Expected tool: {expected_tool}")
        print(f"  Actual tool: {actual_tool}")
        print(f"  Expected arguments: {expected_args}")
        print(f"  Actual arguments: {actual_args}")

    return passed


def main() -> int:
    """Run every memory-tool case."""

    passed = 0
    started = perf_counter()

    for prompt, expected_tool, expected_args in CASES:
        passed += run_case(prompt, expected_tool, expected_args)

    elapsed = perf_counter() - started

    print()
    print(f"Passed: {passed}/{len(CASES)}")
    print(f"Total time: {elapsed:.2f} seconds")

    if passed == len(CASES):
        print("RESULT: PASS")
        return 0

    print("RESULT: FAIL")
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
"""Check whether the local model can produce a valid memory tool call."""

from time import perf_counter

from ollama import ChatResponse, chat


MODEL = "granite4.2:8b"

RETRIEVE_MEMORY_TOOL = {
    "type": "function",
    "function": {
        "name": "retrieve_memory",
        "description": (
            "Search long-term memory and return relevant memory records."
        ),
        "parameters": {
            "type": "object",
            "required": ["query", "limit"],
            "properties": {
                "query": {
                    "type": "string",
                    "description": "The information to search for.",
                },
                "limit": {
                    "type": "integer",
                    "description": "The maximum number of records to return.",
                },
            },
        },
    },
}


def main() -> int:
    """Run one deterministic tool-calling check."""

    messages = [
        {
            "role": "system",
            "content": (
                "You are the RecallTrace support agent. "
                "Use the supplied tool when the user requests memory retrieval. "
                "Do not invent tool results."
            ),
        },
        {
            "role": "user",
            "content": (
                "Before deciding a return request, call retrieve_memory once. "
                "Use the exact query "
                "'DemoMart personalized item return policy' "
                "and request exactly 2 results. Do not answer directly."
            ),
        },
    ]

    started_at = perf_counter()

    response: ChatResponse = chat(
        model=MODEL,
        messages=messages,
        tools=[RETRIEVE_MEMORY_TOOL],
        options={
            "temperature": 0,
            "num_ctx": 4096,
        },
    )

    elapsed_seconds = perf_counter() - started_at
    tool_calls = response.message.tool_calls or []

    print(f"Model: {MODEL}")
    print(f"Elapsed seconds: {elapsed_seconds:.2f}")
    print(f"Prompt tokens: {response.prompt_eval_count}")
    print(f"Generated tokens: {response.eval_count}")

    if len(tool_calls) != 1:
        print("RESULT: FAIL")
        print(f"Expected 1 tool call, received {len(tool_calls)}.")
        print(f"Model text: {response.message.content!r}")
        return 1

    tool_call = tool_calls[0]
    tool_name = tool_call.function.name
    arguments = dict(tool_call.function.arguments)

    print(f"Tool name: {tool_name}")
    print(f"Arguments: {arguments}")

    expected_arguments = {
        "query": "DemoMart personalized item return policy",
        "limit": 2,
    }

    if tool_name != "retrieve_memory":
        print("RESULT: FAIL")
        print("The model selected the wrong tool.")
        return 1

    if arguments != expected_arguments:
        print("RESULT: FAIL")
        print(f"Expected arguments: {expected_arguments}")
        return 1

    print("RESULT: PASS")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
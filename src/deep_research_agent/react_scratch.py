"""A ReAct agent loop with no framework: the model thinks, calls a tool, reads the result, repeats."""

import os
import sys
from datetime import date

import anthropic
from dotenv import load_dotenv
from tavily import TavilyClient

MAX_STEPS = 6

# What the model sees: a name, when to use it, and the arguments it must send.
TOOLS = [
    {
        "name": "web_search",
        "description": "Search the web. Use it for current events or any fact you are not sure about.",
        "input_schema": {
            "type": "object",
            "properties": {"query": {"type": "string", "description": "A short, specific search query"}},
            "required": ["query"],
        },
    }
]


def web_search(query: str) -> str:
    """What actually runs when the model asks for web_search."""
    results = TavilyClient().search(query, max_results=5)["results"]
    if not results:
        return "No results found."
    return "\n\n".join(f"{r['title']}\n{r['url']}\n{r['content']}" for r in results)


TOOL_FUNCTIONS = {"web_search": web_search}


def run_tool(call) -> dict:
    """Run one tool call and wrap the outcome in the format the model expects."""
    print(f"  ACTION       {call.name}({call.input})")
    try:
        output, is_error = TOOL_FUNCTIONS[call.name](**call.input), False
    except Exception as e:  # Tell the model what went wrong so it can try something else.
        output, is_error = f"{type(e).__name__}: {e}", True
    print(f"  OBSERVATION  {'ERROR ' if is_error else ''}{output[:200]!r}...")
    return {"type": "tool_result", "tool_use_id": call.id, "content": output, "is_error": is_error}


def run_agent(question: str) -> str | None:
    client = anthropic.Anthropic()
    model = os.environ["FAST_MODEL"].removeprefix("anthropic:")
    system = f"Today is {date.today()}. Answer the question, searching when needed. Cite the URLs you used."
    messages = [{"role": "user", "content": question}]

    for step in range(1, MAX_STEPS + 1):
        print(f"\n--- Step {step} ---")
        response = client.messages.create(
            model=model, max_tokens=16000, system=system, tools=TOOLS, messages=messages
        )
        text = "".join(block.text for block in response.content if block.type == "text")

        if response.stop_reason == "end_turn":  # No tool requested: this is the final answer.
            return text
        if response.stop_reason != "tool_use":  # Cut off or refused.
            raise RuntimeError(f"Model stopped early: {response.stop_reason}")

        if text:
            print(f"  THOUGHT      {text}")
        # The API has no memory, so add the model's turn and the tool results to the history.
        messages.append({"role": "assistant", "content": response.content})
        results = [run_tool(block) for block in response.content if block.type == "tool_use"]
        messages.append({"role": "user", "content": results})

    return None  # Hard stop: out of steps.


if __name__ == "__main__":
    load_dotenv()
    question = " ".join(sys.argv[1:]) or "What are the biggest AI news stories this week?"
    print(f"QUESTION: {question}")
    print(f"\n=== ANSWER ===\n{run_agent(question) or f'Stopped after {MAX_STEPS} steps without an answer.'}")

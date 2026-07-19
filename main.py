"""CLI entry point.

Interactive:  python main.py
One-shot:     python main.py "Why is nginx returning 502s?"
"""

from __future__ import annotations

import logging
import sys
import uuid

from dotenv import load_dotenv

load_dotenv()

from agent.core import build_agent  # noqa: E402

logging.basicConfig(level=logging.WARNING, format="%(levelname)s %(name)s: %(message)s")

BANNER = """
DevOps AI Agent  (Claude + LangChain/LangGraph)
Type 'exit' to quit. Try:
  - Why is nginx returning 502 errors?
  - Check disk space and find what's eating it
  - Which pod is using the most memory in production?
"""


def _stream(agent, text: str, config: dict) -> None:
    """Stream the agent's reasoning: show each tool call, then the answer."""
    final = None
    for event in agent.stream(
        {"messages": [("user", text)]}, config, stream_mode="values"
    ):
        message = event["messages"][-1]
        for call in getattr(message, "tool_calls", []) or []:
            print(f"  -> {call['name']}({call['args']})")
        final = message
    print("\n" + "=" * 60)
    print(final.content if final else "(no answer)")


def interactive() -> None:
    print(BANNER)
    agent = build_agent()
    config = {"configurable": {"thread_id": str(uuid.uuid4())}}
    while True:
        try:
            text = input("\nYou: ").strip()
        except (KeyboardInterrupt, EOFError):
            print("\nBye!")
            return
        if not text:
            continue
        if text.lower() in {"exit", "quit", "q"}:
            print("Bye!")
            return
        print()
        try:
            _stream(agent, text, config)
        except Exception as exc:  # keep the REPL alive
            print(f"Agent error: {exc}")


def one_shot(query: str) -> None:
    agent = build_agent(with_memory=False)
    result = agent.invoke({"messages": [("user", query)]})
    print(result["messages"][-1].content)


if __name__ == "__main__":
    if len(sys.argv) > 1:
        one_shot(" ".join(sys.argv[1:]))
    else:
        interactive()

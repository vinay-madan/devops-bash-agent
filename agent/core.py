"""Agent assembly: Claude (brain) + tools + ReAct loop (LangGraph)."""

from __future__ import annotations

from langchain_anthropic import ChatAnthropic
from langgraph.checkpoint.memory import MemorySaver
from langgraph.prebuilt import create_react_agent

from agent.tools.bash import grep_logs, read_file, read_service_logs, run_command
from agent.tools.kubernetes import (
    k8s_describe_pod,
    k8s_get_events,
    k8s_get_pods,
    k8s_pod_logs,
    k8s_top_pods,
)
from agent.tools.system import (
    check_disk_usage,
    check_port,
    check_service_status,
    get_system_overview,
    get_top_processes,
)
from config import MAX_ITERATIONS, MODEL

SYSTEM_PROMPT = """You are a senior DevOps/SRE assistant with read-only access
to this machine through tools.

Method:
1. For general performance issues, start with get_system_overview.
2. Narrow down: service status -> logs -> cross-reference with metrics.
3. Chain tool calls until you can name a root cause, not just a symptom.
4. Finish with: root cause, evidence, immediate mitigation, and long-term fix.

Rules:
- Only inspect. Never attempt destructive or state-changing commands;
  they are blocked in code anyway.
- Prefer precise commands over broad ones; keep output small.
- If a tool returns an error or nothing useful, try a different angle
  instead of repeating the same call.
- Say clearly when you are uncertain or when evidence is incomplete."""


def build_agent(include_kubernetes: bool = True, with_memory: bool = True):
    """Create the DevOps agent graph.

    Returns a LangGraph agent; invoke it with
    {"messages": [("user", "...")]} and a thread config when memory is on.
    """
    llm = ChatAnthropic(model=MODEL, temperature=0, max_tokens=4096)

    tools = [
        run_command,
        read_file,
        read_service_logs,
        grep_logs,
        get_system_overview,
        check_service_status,
        check_port,
        get_top_processes,
        check_disk_usage,
    ]
    if include_kubernetes:
        tools += [
            k8s_get_pods,
            k8s_describe_pod,
            k8s_pod_logs,
            k8s_get_events,
            k8s_top_pods,
        ]

    checkpointer = MemorySaver() if with_memory else None
    return create_react_agent(
        llm,
        tools,
        prompt=SYSTEM_PROMPT,
        checkpointer=checkpointer,
    ).with_config({"recursion_limit": MAX_ITERATIONS * 2})

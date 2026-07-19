"""Read-only Kubernetes inspection tools (kubectl wrappers)."""

from __future__ import annotations

import shlex

from langchain_core.tools import tool

from agent.tools.bash import _run

_READ_VERBS = {
    "get",
    "describe",
    "logs",
    "top",
    "explain",
    "version",
    "cluster-info",
    "api-resources",
}


def _kubectl(args: str) -> str:
    verb = args.strip().split()[0] if args.strip() else ""
    if verb not in _READ_VERBS:
        return f"BLOCKED: only read verbs are allowed ({', '.join(sorted(_READ_VERBS))}); got '{verb}'"
    return _run(f"kubectl {args}")


@tool
def k8s_get_pods(namespace: str = "default") -> str:
    """List pods in a namespace with status, restarts, and node placement.

    Use to spot CrashLoopBackOff, Pending, or OOMKilled pods.
    """
    return _kubectl(f"get pods -n {shlex.quote(namespace)} -o wide")


@tool
def k8s_describe_pod(pod_name: str, namespace: str = "default") -> str:
    """Detailed pod state including recent events.

    Use when a pod is failing to see scheduling errors, image pull
    failures, OOM kills, and probe failures.
    """
    return _kubectl(f"describe pod {shlex.quote(pod_name)} -n {shlex.quote(namespace)}")


@tool
def k8s_pod_logs(
    pod_name: str, namespace: str = "default", lines: int = 50, previous: bool = False
) -> str:
    """Fetch container logs from a pod. Set previous=True after a crash
    to read the logs of the terminated container.
    """
    prev = " --previous" if previous else ""
    return _kubectl(
        f"logs {shlex.quote(pod_name)} -n {shlex.quote(namespace)} --tail={int(lines)}{prev}"
    )


@tool
def k8s_get_events(namespace: str = "default") -> str:
    """Recent cluster events in a namespace, sorted by time.

    Shows warnings, evictions, failed scheduling, and restarts.
    """
    return _kubectl(f"get events -n {shlex.quote(namespace)} --sort-by=.lastTimestamp")


@tool
def k8s_top_pods(namespace: str = "default") -> str:
    """CPU and memory usage per pod (requires metrics-server).

    Use to find pods approaching their resource limits.
    """
    return _kubectl(f"top pods -n {shlex.quote(namespace)} --sort-by=memory")

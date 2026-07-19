"""Command safety layer.

Every shell command the agent wants to run passes through here first.
Safety is enforced in code, not in the prompt: the LLM cannot talk its
way past these checks.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from enum import Enum


class Risk(str, Enum):
    SAFE = "safe"  # read-only, always allowed
    SENSITIVE = "sensitive"  # allowed, but logged
    UNKNOWN = "unknown"  # allowed with caution
    BLOCKED = "blocked"  # never allowed


@dataclass
class Verdict:
    allowed: bool
    risk: Risk
    reason: str


# Destructive patterns that are never permitted.
_BLOCKED_PATTERNS: list[str] = [
    r"\brm\s+(-\w*\s+)*-\w*[rf]",  # recursive/forced deletes
    r"\bdd\s+if=",  # raw disk writes
    r"\bmkfs\b",  # format filesystems
    r">\s*/dev/(sd|nvme|vd)",  # writing to block devices
    r"\bchmod\s+-R\s+777\s+/",  # blanket permission opens
    r"\b(shutdown|reboot|halt|poweroff)\b",
    r"\b(userdel|groupdel|passwd)\b",
    r"\biptables\s+(-F|--flush)",
    r"\bnft\s+flush\b",
    r"(curl|wget)[^|;&]*\|\s*(ba)?sh",  # pipe-to-shell installs
    r"\beval\b",
    r"base64\s+(-d|--decode)[^|]*\|",  # decode-and-execute
    r"\bhistory\s+-c\b",
    r":\(\)\s*\{.*\};\s*:",  # fork bomb
]

# Allowed, but worth an audit-log entry.
_SENSITIVE_PREFIXES: tuple[str, ...] = (
    "sudo",
    "su ",
    "ssh ",
    "scp ",
    "rsync",
    "systemctl stop",
    "systemctl restart",
    "systemctl disable",
    "kubectl delete",
    "kubectl drain",
    "kubectl scale",
    "docker rm",
    "docker stop",
    "docker kill",
    "terraform apply",
    "terraform destroy",
    "apt remove",
    "yum remove",
    "dnf remove",
    "pip uninstall",
)

# Unambiguously read-only.
_READONLY_PREFIXES: tuple[str, ...] = (
    "cat ",
    "less ",
    "head ",
    "tail ",
    "grep ",
    "awk ",
    "sed -n",
    "find ",
    "ls",
    "stat ",
    "file ",
    "wc ",
    "ps",
    "top -bn1",
    "uptime",
    "free",
    "df",
    "du",
    "vmstat",
    "iostat",
    "ss ",
    "netstat",
    "lsof",
    "ip a",
    "ip r",
    "ping ",
    "traceroute",
    "dig ",
    "nslookup",
    "host ",
    "systemctl status",
    "systemctl list",
    "journalctl",
    "docker ps",
    "docker logs",
    "docker inspect",
    "docker images",
    "kubectl get",
    "kubectl describe",
    "kubectl logs",
    "kubectl top",
    "git log",
    "git status",
    "git diff",
    "git show",
    "terraform plan",
    "terraform show",
    "terraform output",
    "aws sts get-caller-identity",
    "aws ec2 describe",
    "aws s3 ls",
    "uname",
    "hostname",
    "whoami",
    "id",
    "date",
    "env",
    "which ",
)


def check_command(command: str) -> Verdict:
    """Classify a shell command and decide whether it may run."""
    normalized = " ".join(command.strip().split()).lower()

    for pattern in _BLOCKED_PATTERNS:
        if re.search(pattern, normalized):
            return Verdict(False, Risk.BLOCKED, f"matched blocked pattern: {pattern}")

    for prefix in _SENSITIVE_PREFIXES:
        if (
            normalized.startswith(prefix)
            or f"&& {prefix}" in normalized
            or f"; {prefix}" in normalized
        ):
            return Verdict(
                True, Risk.SENSITIVE, f"sensitive operation: {prefix.strip()}"
            )

    for prefix in _READONLY_PREFIXES:
        if normalized.startswith(prefix):
            return Verdict(True, Risk.SAFE, "read-only command")

    return Verdict(True, Risk.UNKNOWN, "not in any allow/deny list")

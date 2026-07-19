"""Core bash execution and file/log inspection tools."""

from __future__ import annotations

import logging
import shlex
import subprocess
from pathlib import Path

from langchain_core.tools import tool

from agent.safety import Risk, check_command
from config import COMMAND_TIMEOUT, MAX_TOOL_OUTPUT

logger = logging.getLogger("devops_agent.audit")


def _truncate(text: str, limit: int = MAX_TOOL_OUTPUT) -> str:
    if len(text) <= limit:
        return text
    half = limit // 2
    return f"{text[:half]}\n... [output truncated] ...\n{text[-half:]}"


def _run(command: str, timeout: int = COMMAND_TIMEOUT) -> str:
    try:
        result = subprocess.run(
            command, shell=True, capture_output=True, text=True, timeout=timeout
        )
    except subprocess.TimeoutExpired:
        return f"Command timed out after {timeout}s"
    output = result.stdout or result.stderr or "(no output)"
    if result.returncode != 0:
        return f"Exit code {result.returncode}:\n{_truncate(output)}"
    return _truncate(output)


@tool
def run_command(command: str) -> str:
    """Run a shell command and return its output.

    Use for inspecting the system: service status, processes, network,
    disk, package versions. Destructive commands are blocked in code.

    Examples: "systemctl status nginx", "df -h", "ss -tlnp"
    """
    verdict = check_command(command)
    if not verdict.allowed:
        return f"BLOCKED: {verdict.reason}"
    if verdict.risk is Risk.SENSITIVE:
        logger.warning("SENSITIVE command executed: %s", command)
    return _run(command)


@tool
def read_file(file_path: str) -> str:
    """Read a file's contents (configs, unit files, scripts).

    Large files are truncated to show the beginning and end.
    Examples: "/etc/nginx/nginx.conf", "/etc/fstab"
    """
    path = Path(file_path)
    try:
        content = path.read_text(errors="replace")
    except FileNotFoundError:
        return f"File not found: {file_path}"
    except PermissionError:
        return f"Permission denied: {file_path}"
    except IsADirectoryError:
        return f"{file_path} is a directory; use run_command('ls -la {file_path}')"
    return _truncate(content, 4000)


@tool
def read_service_logs(service_name: str, lines: int = 50) -> str:
    """Read recent journald logs for a systemd service.

    Use to diagnose crashes, errors, and restarts.
    Examples: read_service_logs("nginx"), read_service_logs("docker", lines=100)
    """
    safe_name = shlex.quote(service_name)
    return _run(f"journalctl -u {safe_name} -n {int(lines)} --no-pager -o short-iso")


@tool
def grep_logs(log_path: str, pattern: str, context_lines: int = 2) -> str:
    """Search a log file for a pattern, with surrounding context lines.

    Use to locate specific errors, IPs, or events.
    Example: grep_logs("/var/log/nginx/error.log", "upstream timed out")
    """
    cmd = (
        f"grep -i -C {int(context_lines)} {shlex.quote(pattern)} "
        f"{shlex.quote(log_path)} | tail -n 100"
    )
    return _run(cmd)

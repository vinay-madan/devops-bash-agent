"""System health and resource inspection tools."""

from __future__ import annotations

import shlex
from datetime import datetime

import psutil
from langchain_core.tools import tool

from agent.tools.bash import _run


@tool
def get_system_overview() -> str:
    """Snapshot of CPU, memory, disk, load average, and uptime.

    Call this first for any general performance or "server is slow" issue.
    """
    cpu = psutil.cpu_percent(interval=1)
    mem = psutil.virtual_memory()
    disk = psutil.disk_usage("/")
    load1, load5, load15 = psutil.getloadavg()
    boot = datetime.fromtimestamp(psutil.boot_time())
    uptime = datetime.now() - boot
    gib = 1024**3
    return (
        f"System overview @ {datetime.now():%Y-%m-%d %H:%M:%S}\n"
        f"CPU:    {cpu:.0f}% ({psutil.cpu_count()} cores)\n"
        f"Memory: {mem.percent:.0f}% ({mem.used / gib:.1f} / {mem.total / gib:.1f} GiB)\n"
        f"Disk /: {disk.percent:.0f}% ({disk.used / gib:.1f} / {disk.total / gib:.1f} GiB)\n"
        f"Load:   {load1:.2f}, {load5:.2f}, {load15:.2f}\n"
        f"Uptime: {uptime.days}d {uptime.seconds // 3600}h"
    )


@tool
def check_service_status(service_name: str) -> str:
    """Check whether a systemd service is active, and its recent state.

    Examples: check_service_status("nginx"), check_service_status("postgresql")
    """
    return _run(f"systemctl status {shlex.quote(service_name)} --no-pager")


@tool
def check_port(port: int) -> str:
    """Show which process is listening on a TCP port, if any.

    Examples: check_port(80), check_port(5432)
    """
    out = _run(f"ss -tlnp 'sport = :{int(port)}'")
    if out.strip().splitlines()[1:] == []:
        return f"Nothing is listening on port {port}"
    return out


@tool
def get_top_processes(sort_by: str = "cpu") -> str:
    """Top 10 processes by resource usage. sort_by is "cpu" or "memory".

    Use to find runaway processes causing load or memory pressure.
    """
    flag = "-%cpu" if sort_by == "cpu" else "-%mem"
    return _run(f"ps aux --sort={flag} | head -n 11")


@tool
def check_disk_usage(path: str = "/") -> str:
    """Disk usage for a path plus its largest subdirectories.

    Use when disk space is low to find what is consuming it.
    Examples: check_disk_usage("/var/log")
    """
    quoted = shlex.quote(path)
    df = _run(f"df -h {quoted}")
    du = _run(f"du -sh {quoted}/* 2>/dev/null | sort -rh | head -n 10")
    return f"df for {path}:\n{df}\n\nLargest entries:\n{du}"

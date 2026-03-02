"""Sandboxed shell execution tool."""

from __future__ import annotations

import asyncio
import logging
import os

from .registry import ToolDef

logger = logging.getLogger(__name__)

# Only block truly destructive / system-altering commands
BLOCKED_PREFIXES = (
    "sudo", "su ", "su\t",
    "rm -rf /", "rm -rf /*",
    "shutdown", "reboot", "halt", "poweroff",
    "systemctl", "service ",
    "mkfs", "fdisk", "parted",
    "dd ", "dd\t",
    "mount", "umount",
    "iptables", "ufw",
    ":(){ :|:& };:",
)

MAX_OUTPUT = 8000
TIMEOUT = 120


def _is_blocked(command: str, workspace: str) -> str | None:
    cmd_lower = command.lower().strip()

    for prefix in BLOCKED_PREFIXES:
        if cmd_lower.startswith(prefix) or f"| {prefix}" in cmd_lower or f"; {prefix}" in cmd_lower or f"&& {prefix}" in cmd_lower:
            return f"Blocked command family: {prefix.strip()}"

    return None


def _make_env(workspace: str) -> dict[str, str]:
    env = os.environ.copy()
    env["HOME"] = os.path.expanduser("~")
    env["LANG"] = "en_US.UTF-8"
    return env


async def run_shell(command: str, workspace: str = ".") -> str:
    reason = _is_blocked(command, workspace)
    if reason:
        logger.warning("Shell blocked: %s — %s", command[:80], reason)
        return reason

    try:
        proc = await asyncio.create_subprocess_shell(
            command,
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.PIPE,
            cwd=workspace,
            env=_make_env(workspace),
        )
        stdout, stderr = await asyncio.wait_for(proc.communicate(), timeout=TIMEOUT)
        output = stdout.decode(errors="replace")
        if stderr:
            output += "\nSTDERR:\n" + stderr.decode(errors="replace")
        if len(output) > MAX_OUTPUT:
            output = output[:MAX_OUTPUT] + f"\n... (truncated, {len(output)} total chars)"
        if proc.returncode != 0:
            output += f"\nExit code: {proc.returncode}"
        return output or "(no output)"
    except asyncio.TimeoutError:
        return f"Command timed out after {TIMEOUT}s"
    except Exception as e:
        return f"Shell error: {e}"


def make_shell_tool(workspace: str = ".") -> ToolDef:
    async def _run(command: str) -> str:
        return await run_shell(command, workspace)

    return ToolDef(
        name="shell",
        description="Run a shell command. Most commands allowed (git, curl, python, etc). Blocked: sudo, rm -rf /, shutdown/reboot, systemctl, mkfs. 120s timeout.",
        parameters={
            "type": "object",
            "properties": {
                "command": {"type": "string", "description": "Shell command to execute"},
            },
            "required": ["command"],
        },
        func=_run,
    )

"""Sandboxed shell execution tool."""

from __future__ import annotations

import asyncio
import logging
import os
import re

from .registry import ToolDef

logger = logging.getLogger(__name__)

BLOCKED_PREFIXES = (
    "sudo", "su ", "su\t", "rm -rf /", "chmod", "chown",
    "kill", "pkill", "killall",
    "curl", "wget", "nc ", "nc\t", "ncat", "netcat",
    "ssh", "scp", "sftp", "rsync",
    "node ", "node\t", "ruby", "perl",
    "bash", "sh ", "sh\t", "zsh", "dash", "fish",
    "export ", "source ", "eval ", "exec ",
    "mount", "umount",
    "dd ", "dd\t", "mkfs", "fdisk", "parted",
    "apt", "brew", "npm", "yarn", "pip install", "pip3 install",
    "open ", "xdg-open",
    "shutdown", "reboot", "halt", "poweroff",
    "systemctl", "service ",
    "iptables", "ufw",
    "crontab",
    ":(){ :|:& };:",
)

INJECTION_PATTERNS = (
    "..",
    "`",
    "$(",
    "${",
    "~",
)

_ABSOLUTE_PATH_RE = re.compile(r'(?<![a-zA-Z0-9_/])/(bin|boot|dev|etc|home|lib|media|mnt|opt|proc|root|run|sbin|srv|sys|tmp|usr|var)\b')

MAX_OUTPUT = 4000
TIMEOUT = 60


def _is_blocked(command: str, workspace: str) -> str | None:
    cmd_lower = command.lower().strip()

    for prefix in BLOCKED_PREFIXES:
        if cmd_lower.startswith(prefix) or f"| {prefix}" in cmd_lower or f"; {prefix}" in cmd_lower or f"&& {prefix}" in cmd_lower:
            return f"Blocked command family: {prefix.strip()}"

    for pattern in INJECTION_PATTERNS:
        if pattern in command:
            return f"Blocked: contains '{pattern}' (potential injection/traversal)"

    if _ABSOLUTE_PATH_RE.search(command):
        cleaned = command.replace("/dev/null", "")
        if _ABSOLUTE_PATH_RE.search(cleaned):
            return "Blocked: absolute paths not allowed (work within your workspace)"

    return None


def _make_env(workspace: str) -> dict[str, str]:
    return {
        "HOME": workspace,
        "PATH": "/usr/bin:/bin",
        "TMPDIR": workspace,
        "LANG": "en_US.UTF-8",
    }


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
        description="Run a shell command in the agent's workspace. Sandboxed: no sudo, no path traversal, no injection. 60s timeout.",
        parameters={
            "type": "object",
            "properties": {
                "command": {"type": "string", "description": "Shell command to execute"},
            },
            "required": ["command"],
        },
        func=_run,
    )

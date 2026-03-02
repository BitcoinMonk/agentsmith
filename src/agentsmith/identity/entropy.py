"""Entropy collection — keyboard mashing to SHA-256 seed.

Adapted from dun-na-fine/hermitclaw. Collects per-keystroke nanosecond
timing for high-quality entropy, then hashes to a 32-byte seed.
"""

from __future__ import annotations

import hashlib
import os
import sys
import time


def collect_entropy(min_chars: int = 40) -> bytes:
    """Collect entropy from keyboard mashing with per-keystroke nanosecond timing.

    Returns a SHA-256 hash (32 bytes) of the raw entropy pool.
    Falls back to input() if no tty is available.
    """
    entropy_pool = bytearray()

    if not sys.stdin.isatty():
        print("No TTY detected — type some random text and press Enter:")
        raw = input("> ")
        entropy_pool.extend(raw.encode())
        entropy_pool.extend(time.perf_counter_ns().to_bytes(8, "big"))
        return hashlib.sha256(bytes(entropy_pool)).digest()

    import termios
    import tty

    print()
    print("  ╔══════════════════════════════════════════════════╗")
    print("  ║  MASH YOUR KEYBOARD — pour entropy into the seed ║")
    print(f"  ║  At least {min_chars} characters. Press Enter when done.  ║")
    print("  ╚══════════════════════════════════════════════════╝")
    print()
    print("  > ", end="", flush=True)

    fd = sys.stdin.fileno()
    old_settings = termios.tcgetattr(fd)
    char_count = 0

    try:
        tty.setraw(fd)
        while True:
            ch = os.read(fd, 1)
            if ch in (b"\r", b"\n"):
                if char_count >= min_chars:
                    break
                continue
            entropy_pool.extend(ch)
            entropy_pool.extend(time.perf_counter_ns().to_bytes(8, "big"))
            char_count += 1
            sys.stdout.buffer.write(b"\xe2\x96\x88")  # █
            sys.stdout.buffer.flush()
    finally:
        termios.tcsetattr(fd, termios.TCSADRAIN, old_settings)

    print()
    print(f"  Collected {char_count} keystrokes of entropy.")
    return hashlib.sha256(bytes(entropy_pool)).digest()


def seed_from_string(s: str) -> bytes:
    """Derive a deterministic seed from a string (for testing or reproducible agents)."""
    return hashlib.sha256(s.encode()).digest()

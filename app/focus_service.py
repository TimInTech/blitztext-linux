"""Best-effort desktop focus detection."""
from __future__ import annotations
import os
import subprocess


def active_window_id() -> str | None:
    session = os.getenv("XDG_SESSION_TYPE", "").lower()
    if session == "wayland" or (not session and os.getenv("WAYLAND_DISPLAY")):
        if "kde" not in os.getenv("XDG_CURRENT_DESKTOP", "").lower().split(":") and not os.getenv("KDE_FULL_SESSION"):
            return None
        tool = "kdotool"
    elif session == "x11" or (not session and os.getenv("DISPLAY")):
        tool = "xdotool"
    else:
        return None
    try:
        result = subprocess.run([tool, "getactivewindow"], timeout=2, check=True,
                                capture_output=True, text=True)
        value = result.stdout.strip()
        return value if value and value != "0" and len(value.split()) == 1 else None
    except (OSError, subprocess.SubprocessError, ValueError):
        return None


def same_target(before, after) -> bool:
    return bool(before and before == after)

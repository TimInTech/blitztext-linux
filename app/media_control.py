"""Best-effort control of individual MPRIS players."""
import subprocess


def _run(*args):
    try:
        return subprocess.run(["playerctl", *args], timeout=2, check=True,
                              capture_output=True, text=True).stdout.strip()
    except Exception:
        return None


def _valid(name):
    # Reject playerctl selectors that could address multiple players.
    return isinstance(name, str) and name and name != "%any" and "," not in name


def pause_playing():
    paused = []
    for name in dict.fromkeys((_run("--list-all") or "").splitlines()):
        if _valid(name) and _run("--player", name, "status") == "Playing":
            if _run("--player", name, "pause") is not None:
                paused.append(name)
    return paused


def resume(players):
    """Resume only the successfully paused names supplied by the caller."""
    try:
        if isinstance(players, str):
            players = [players]
        for name in dict.fromkeys(players):
            if _valid(name):
                _run("--player", name, "play")
    except Exception:
        return

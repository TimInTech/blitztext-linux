"""Keep the user-level desktop entry and icon in sync with the running app.

Release updates only ship ``app/`` and ``run.sh``, so ``scripts/install.sh`` is
not re-run. Installing the entry at startup keeps dock name and icon correct
after an update. Everything is best-effort and never raises.
"""
from __future__ import annotations

import logging
import os
import shutil
import subprocess
from pathlib import Path

DESKTOP_FILE_NAME = "blitztext-linux"

_TEMPLATE = """[Desktop Entry]
Type=Application
Name=Blitztext
GenericName=Speech to Text
Comment=Dictation and AI text tools in the tray
Exec={exec}
Icon=blitztext-linux
Terminal=false
Categories=AudioVideo;Audio;
StartupWMClass=blitztext-linux
StartupNotify=false
"""


def render_desktop_entry(launcher: str) -> str:
    return _TEMPLATE.format(exec=launcher)


def _write_if_changed(path: Path, data: bytes) -> bool:
    if path.is_file() and path.read_bytes() == data:
        return False
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(data)
    return True


def _safe_launcher(launcher: str) -> bool:
    """Accept only an existing absolute file without characters that Exec= treats specially."""
    if any(ch in launcher for ch in '\n\r\t"%$`\\') or not Path(launcher).is_absolute():
        return False
    return Path(launcher).is_file()


def ensure_desktop_entry(icon_source: Path, launcher: str | None = None,
                         data_home: Path | None = None) -> bool:
    """Install/refresh the .desktop file and icon; return True if anything changed."""
    if os.environ.get("FLATPAK_ID") or Path("/.flatpak-info").exists():
        return False
    launcher = launcher or os.environ.get("BLITZTEXT_LAUNCHER", "")
    if not launcher or not _safe_launcher(launcher) or not icon_source.is_file():
        return False
    try:
        data_home = data_home or Path(os.environ.get("XDG_DATA_HOME") or Path.home() / ".local/share")
        data_home = Path(os.path.abspath(data_home))
        icon_root = data_home / "icons/hicolor"
        apps = data_home / "applications"
        changed = _write_if_changed(apps / f"{DESKTOP_FILE_NAME}.desktop",
                                    render_desktop_entry(launcher).encode())
        changed |= _write_if_changed(icon_root / "scalable/apps" / f"{DESKTOP_FILE_NAME}.svg",
                                     icon_source.read_bytes())
        if changed:
            for cmd in (["gtk-update-icon-cache", "-q", "-t", "-f", str(icon_root)],
                        ["update-desktop-database", "-q", str(apps)]):
                if shutil.which(cmd[0]):
                    subprocess.run(cmd, check=False, timeout=20,
                                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        return changed
    except Exception as exc:  # pragma: no cover - cosmetic only
        logging.debug("Desktop entry install skipped: %s", exc)
        return False

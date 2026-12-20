from __future__ import annotations

from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DESKTOP = ROOT / "packaging" / "blitztext-linux.desktop"


def _entries() -> dict[str, str]:
    data = {}
    for line in DESKTOP.read_text(encoding="utf-8").splitlines():
        if "=" in line and not line.startswith("["):
            key, value = line.split("=", 1)
            data[key] = value
    return data


def test_desktop_entry_matches_app_id_and_icon():
    from app.blitztext_linux import DESKTOP_FILE_NAME

    entries = _entries()
    assert DESKTOP.stem == DESKTOP_FILE_NAME
    assert entries["StartupWMClass"] == DESKTOP_FILE_NAME
    assert entries["Name"] == "Blitztext"
    icon = entries["Icon"]
    assert (ROOT / "app" / "assets" / f"{icon}.svg").is_file()


def test_install_script_installs_desktop_entry():
    script = (ROOT / "scripts" / "install.sh").read_text(encoding="utf-8")
    assert "install_desktop_entry" in script
    assert "scalable/apps/blitztext-linux.svg" in script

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
    from app.desktop_entry import DESKTOP_FILE_NAME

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


def test_runtime_entry_matches_packaged_file_and_installs(tmp_path):
    from app.desktop_entry import ensure_desktop_entry, render_desktop_entry

    placeholder = "%BLITZTEXT_DIR%/run.sh"
    assert render_desktop_entry(placeholder) == DESKTOP.read_text(encoding="utf-8")

    icon = ROOT / "app" / "assets" / "blitztext-linux.svg"
    launcher = tmp_path / "run.sh"
    launcher.write_text("#!/bin/sh\n")
    assert ensure_desktop_entry(icon, str(launcher), tmp_path) is True
    assert f"Exec={launcher}" in (tmp_path / "applications/blitztext-linux.desktop").read_text()
    assert (tmp_path / "icons/hicolor/scalable/apps/blitztext-linux.svg").is_file()
    assert ensure_desktop_entry(icon, str(launcher), tmp_path) is False
    assert ensure_desktop_entry(icon, "relative/run.sh", tmp_path) is False
    assert ensure_desktop_entry(icon, str(tmp_path / "a\"b.sh"), tmp_path) is False

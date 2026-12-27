"""Version comparison and notes for the automatic release."""
from __future__ import annotations

from pathlib import Path

import pytest

from scripts.release_plan import app_version, changelog_section, plan

ROOT = Path(__file__).resolve().parents[1]
CHANGELOG = "# Changelog\n\n## [Unreleased]\n\n## [1.10.0] - 2026-01-02\n\n- New\n\n## [1.9.0] - 2026-01-01\n\n- Old\n"


def _source(tmp_path, version, changelog=CHANGELOG):
    (tmp_path / "app").mkdir()
    (tmp_path / "app/__init__.py").write_text(f'__version__ = "{version}"\n')
    (tmp_path / "CHANGELOG.md").write_text(changelog)
    return tmp_path


def test_higher_version_is_released_with_its_own_notes(tmp_path):
    assert plan(_source(tmp_path, "1.10.0"), "v1.9.0") == (True, "v1.10.0", "- New\n")


@pytest.mark.parametrize("latest", ["v1.10.0", "v1.11.0", "2.0.0"])
def test_same_or_older_version_is_not_released(tmp_path, latest):
    assert plan(_source(tmp_path, "1.10.0"), latest)[0] is False


def test_new_version_without_changelog_is_refused(tmp_path):
    with pytest.raises(ValueError, match="CHANGELOG"):
        plan(_source(tmp_path, "1.12.0"), "v1.10.0")


@pytest.mark.parametrize("version", ["1.2", "1.2.3rc1", "01.2.3", "1.2.3\nrelease=true"])
def test_unstable_version_is_refused(tmp_path, version):
    source = _source(tmp_path, "1.0.0")
    (source / "app/__init__.py").write_text(f"__version__ = {version!r}\n")
    with pytest.raises(ValueError, match="stable"):
        plan(source, "v1.0.0")


def test_repository_version_has_changelog_entries():
    text = (ROOT / "CHANGELOG.md").read_text(encoding="utf-8")
    assert changelog_section(text, app_version(ROOT))

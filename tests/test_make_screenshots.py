"""Unit-Tests für die reinen Hilfsfunktionen aus ``scripts/_make_screenshots.py``.

Das Skript ist ein manuell ausgeführter Asset-Generator (Screenshots)
und kein Teil der ausgelieferten App. Getestet werden daher gezielt die reinen,
deterministischen Funktionen, die ohne ``QApplication`` auskommen:

* ``_tab_index`` – sprach- und reihenfolgenstabiler Settings-Tab-Lookup

``scripts/`` ist kein Package; das Modul wird daher per ``importlib`` über den
Dateipfad geladen. Ein reiner Import erzeugt keine ``QApplication`` (verifiziert),
sodass die Tests ungated laufen können.
"""
from __future__ import annotations

import importlib.util
from pathlib import Path

import pytest

# Pillow ist eine reine Dev-/Tooling-Abhängigkeit (siehe requirements-dev.txt).
# Fehlt sie in einer Teilumgebung, werden diese Tests sauber übersprungen statt
# die Collection der gesamten Suite abzubrechen.
pytest.importorskip("PIL")


from app.i18n import set_language, t, tq  # noqa: E402

_MODULE_PATH = Path(__file__).resolve().parent.parent / "scripts" / "_make_screenshots.py"


def _load_module():
    spec = importlib.util.spec_from_file_location("_make_screenshots_under_test", _MODULE_PATH)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


screenshots = _load_module()


# --------------------------------------------------------------------------- #
# _tab_index  (Regressionsschutz: vormals zeigte "ai-workflows" auf den
#              falschen Index 2 = General statt 1 = Workflows)
# --------------------------------------------------------------------------- #
class _FakeTabs:
    """Minimaler QTabWidget-Stub: bildet nur count() und tabText() ab."""

    def __init__(self, titles: list[str]) -> None:
        self._titles = titles

    def count(self) -> int:
        return len(self._titles)

    def tabText(self, index: int) -> str:
        return self._titles[index]


@pytest.mark.parametrize("lang", ["en", "de"])
def test_tab_index_resolves_keys_independent_of_language(lang):
    # Arrange: reale Tab-Reihenfolge speech, workflows, general in aktueller Sprache
    set_language(lang)
    tabs = _FakeTabs([
        tq("settings.tab.speech"),
        tq("settings.tab.workflows"),
        tq("settings.tab.general"),
    ])

    # Act / Assert: Lookup trifft die korrekten Indizes (Workflows == 1, nicht 2)
    assert screenshots._tab_index(tabs, "settings.tab.speech") == 0
    assert screenshots._tab_index(tabs, "settings.tab.workflows") == 1
    assert screenshots._tab_index(tabs, "settings.tab.general") == 2


def test_tab_index_raises_for_unknown_tab():
    # Arrange
    set_language("en")
    tabs = _FakeTabs([tq("settings.tab.general")])

    # Act / Assert
    with pytest.raises(ValueError):
        screenshots._tab_index(tabs, "settings.tab.workflows")

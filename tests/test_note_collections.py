"""Tests for named dictation collections (Qt-free)."""
from __future__ import annotations

import os
import re
import stat
import subprocess
import sys
import threading
from datetime import datetime
from pathlib import Path
from urllib.parse import unquote

import pytest

from app import note_collections
from app.feature_settings import FeatureSettings
from app.note_collections import (
    DEFAULT_COLLECTION,
    MAX_NAME_CHARS,
    CollectionConflict,
    CollectionStore,
    sanitize_name,
    store_from_settings,
)

REPO_ROOT = Path(__file__).resolve().parents[1]
WHEN = datetime(2026, 12, 19, 14, 3, 22)
FRONT_MATTER = "---\ntags: [blitztext, sammlung]\nerstellt: 2026-12-19\nherkunft: eigen\n---\n\n"


@pytest.fixture
def store(tmp_path):
    return CollectionStore(tmp_path / "Sammlungen")


@pytest.fixture
def vault(tmp_path):
    return CollectionStore(tmp_path / "vault" / "Blitztext", vault=True)


@pytest.fixture
def umask_022():
    previous = os.umask(0o022)
    yield
    os.umask(previous)


def _mode(path: Path) -> int:
    return stat.S_IMODE(path.stat().st_mode)


def _files(folder: Path) -> list[str]:
    return sorted(str(path.relative_to(folder)) for path in folder.rglob("*") if not path.is_dir())


# -- names ------------------------------------------------------------------

@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        ("Blitztext", "Blitztext"),
        ("Müller Straße", "Müller Straße"),
        ("U\u0308bung", "Übung"),
        ("  viel   Platz  ", "viel Platz"),
        ("Projekt A/B", "Projekt A-B"),
        ("a\\b", "a-b"),
        ("Zeile\nzwei\x00\x1b", "Zeile zwei"),
        (".versteckt", "versteckt"),
        ("Wer? Was: Wo", "Wer- Was- Wo"),
        ("Notiz v1.2", "Notiz v1.2"),
        ("CON", "_CON"),
        ("nul.txt", "_nul.txt"),
        ("", DEFAULT_COLLECTION),
        (" \t\n", DEFAULT_COLLECTION),
        ("..", DEFAULT_COLLECTION),
        ("///", DEFAULT_COLLECTION),
    ],
)
def test_sanitize_name(raw, expected):
    assert sanitize_name(raw) == expected


@pytest.mark.parametrize("raw", ["../../etc/passwd", "x" * 500, "ä" * 500, "😀" * 500, "con." + "y" * 99])
def test_sanitized_name_is_one_short_stable_component(raw):
    name = sanitize_name(raw)
    assert name and not name.startswith(".")
    assert "/" not in name
    assert len(name) <= MAX_NAME_CHARS
    assert len(f"{name}.md".encode()) <= 255
    assert sanitize_name(name) == name


# -- append and read --------------------------------------------------------

def test_three_dictations_end_up_in_order(store):
    for text in ("eins", "zwei", "drei"):
        path = store.append("Blitztext", text, when=WHEN)
    assert path == store.root / "Blitztext.md"
    heading = "## 2026-12-19T14:03:22\n\n"
    assert store.read("Blitztext") == f"{heading}eins\n\n{heading}zwei\n\n{heading}drei\n"
    assert _files(store.root) == ["Blitztext.md"]


def test_append_without_time_uses_parseable_iso_heading(store):
    store.append("A", "Text")
    heading = store.read("A").splitlines()[0]
    assert heading.startswith("## ")
    assert datetime.fromisoformat(heading[3:]).tzinfo is not None


@pytest.mark.parametrize("text", ["", "   ", "\n\t\n"])
def test_blank_text_is_not_appended(store, text):
    assert store.append("A", text) == store.root / "A.md"
    assert not (store.root / "A.md").exists()
    store.append("A", "Text", when=WHEN)
    before = store.read("A")
    store.append("A", text)
    assert store.read("A") == before


@pytest.mark.parametrize("saved", ["Mein Text", "Mein Text\n", "Mein Text\n\n"])
def test_append_after_editor_save_starts_a_new_paragraph(store, saved):
    store.write("A", saved)
    store.append("A", "neu", when=WHEN)
    assert store.read("A") == "Mein Text\n\n## 2026-12-19T14:03:22\n\nneu\n"


def test_each_append_is_a_single_write(vault, monkeypatch):
    real_write = os.write
    calls = []

    def spy(fd, data):
        calls.append(bytes(data))
        return real_write(fd, data)

    monkeypatch.setattr(note_collections.os, "write", spy)
    vault.append("A", "eins", when=WHEN)
    vault.append("A", "zwei", when=WHEN)
    assert len(calls) == 2
    assert b"".join(calls).decode() == vault.read("A")


def test_partial_write_is_reported(store, monkeypatch):
    real_write = os.write
    monkeypatch.setattr(note_collections.os, "write", lambda fd, data: real_write(fd, data[:5]))
    with pytest.raises(OSError):
        store.append("A", "Text")


def test_read_missing_collection_raises(store):
    with pytest.raises(FileNotFoundError):
        store.read("Fehlt")


# -- parallel appends -------------------------------------------------------

def _assert_complete_blocks(content: str, workers: int, count: int) -> None:
    body = content.removeprefix(FRONT_MATTER)
    blocks = [block for block in re.split(r"^## 2026-12-19T14:03:22\n\n", body, flags=re.M) if block]
    labels = []
    for block in blocks:
        label, payload = block.strip("\n").split(" ", 1)
        assert payload == "ä" * 3000
        labels.append(label)
    assert sorted(labels) == sorted(f"{w}-{i}" for w in range(workers) for i in range(count))
    # Every writer sees its own dictations in the order it made them.
    for worker in range(workers):
        own = [label for label in labels if label.startswith(f"{worker}-")]
        assert own == [f"{worker}-{i}" for i in range(count)]


def test_parallel_appends_from_threads(vault):
    errors = []
    barrier = threading.Barrier(8)

    def work(worker):
        try:
            barrier.wait()
            for index in range(20):
                vault.append("Parallel", f"{worker}-{index} " + "ä" * 3000, when=WHEN)
        except Exception as exc:  # reported by the main thread
            errors.append(exc)

    threads = [threading.Thread(target=work, args=(worker,)) for worker in range(8)]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join()
    assert errors == []
    content = vault.read("Parallel")
    assert content.startswith(FRONT_MATTER)
    assert content.count("herkunft: eigen") == 1
    _assert_complete_blocks(content, 8, 20)


_PROCESS_CODE = """
import sys
from datetime import datetime
from pathlib import Path
from app.note_collections import CollectionStore
store = CollectionStore(Path(sys.argv[1]), vault=True)
for index in range(20):
    store.append("Parallel", f"{sys.argv[2]}-{index} " + "\\u00e4" * 3000,
                 when=datetime(2026, 12, 19, 14, 3, 22))
"""


def test_parallel_appends_from_processes(vault):
    # Popen on purpose: conftest replaces subprocess.run for the whole suite.
    processes = [
        subprocess.Popen([sys.executable, "-c", _PROCESS_CODE, str(vault.root), str(worker)], cwd=REPO_ROOT)
        for worker in range(4)
    ]
    assert [process.wait(timeout=60) for process in processes] == [0] * 4
    content = vault.read("Parallel")
    assert content.startswith(FRONT_MATTER)
    assert content.count("herkunft: eigen") == 1
    _assert_complete_blocks(content, 4, 20)


# -- staying inside the folder ----------------------------------------------

@pytest.mark.parametrize("name", ["../draussen", "..", "a/../../b", "..\\x", "/etc/passwd", " /tmp/x", "\\x"])
def test_path_escape_is_rejected(store, tmp_path, name):
    store.append("Innen", "Text")
    before = _files(tmp_path)
    for call in (
        lambda: store.append(name, "Text"),
        lambda: store.write(name, "Text"),
        lambda: store.read(name),
        lambda: store.get_or_create(name),
        lambda: store.rename("Innen", name),
        lambda: store.rename(name, "Neu"),
    ):
        with pytest.raises(ValueError):
            call()
    assert _files(tmp_path) == before


@pytest.mark.parametrize("target_exists", [True, False])
def test_symlink_to_outside_is_rejected_and_not_listed(store, tmp_path, target_exists):
    outside = tmp_path / "geheim.md"
    if target_exists:
        outside.write_text("privat", encoding="utf-8")
    store.append("Innen", "Text")
    (store.root / "Link.md").symlink_to(outside)
    for call in (
        lambda: store.append("Link", "Text"),
        lambda: store.write("Link", "Text"),
        lambda: store.read("Link"),
        lambda: store.get_or_create("Link"),
    ):
        with pytest.raises(ValueError):
            call()
    assert outside.exists() is target_exists
    if target_exists:
        assert outside.read_text(encoding="utf-8") == "privat"
    assert [item.name for item in store.list()] == ["Innen"]


def test_symlink_inside_root_is_kept_on_save(store):
    store.write("Original", "alt")
    link = store.root / "Alias.md"
    link.symlink_to("Original.md")
    store.write("Alias", "neu")
    assert link.is_symlink()
    assert store.read("Original") == "neu"


def test_root_may_be_a_symlink(tmp_path):
    (tmp_path / "echt").mkdir()
    (tmp_path / "link").symlink_to(tmp_path / "echt")
    store = CollectionStore(tmp_path / "link")
    store.append("A", "Text")
    assert (tmp_path / "echt" / "A.md").is_file()
    assert [item.name for item in store.list()] == ["A"]


# -- list, create, rename ---------------------------------------------------

def test_list_shows_only_markdown_files_sorted_without_case(store):
    assert store.list() == []
    for name in ("beta", "Alpha", "Gamma"):
        store.get_or_create(name)
    (store.root / ".versteckt.md").write_text("x", encoding="utf-8")
    (store.root / "bild.png").write_bytes(b"x")
    (store.root / "ordner.md").mkdir()
    (store.root / "unter").mkdir()
    (store.root / "unter" / "tief.md").write_text("x", encoding="utf-8")
    assert [item.name for item in store.list()] == ["Alpha", "beta", "Gamma"]
    assert store.list()[0].path == store.root / "Alpha.md"


@pytest.mark.parametrize("name", ["Wer?", "U\u0308bung", "Punkt."])
def test_every_listed_name_opens_its_own_file(store, name):
    store.get_or_create("Anlegen")
    (store.root / f"{name}.md").write_text("vorhanden", encoding="utf-8")
    assert name in [item.name for item in store.list()]
    assert store.read(name) == "vorhanden"
    store.append(name, "mehr")
    assert len(store.list()) == 2


def test_get_or_create_keeps_existing_content(store):
    store.append("A", "Text", when=WHEN)
    before = store.read("A")
    assert store.get_or_create("A").path == store.root / "A.md"
    assert store.read("A") == before


def test_rename(store):
    store.append("Alt", "Text", when=WHEN)
    before = store.read("Alt")
    renamed = store.rename("Alt", "Neu: Größe")
    assert renamed.name == "Neu- Größe"
    assert store.read(renamed.name) == before
    assert [item.name for item in store.list()] == ["Neu- Größe"]
    assert store.rename(renamed.name, renamed.name) == renamed


def test_rename_collision_overwrites_nothing(store):
    store.write("A", "Inhalt A")
    store.write("B", "Inhalt B")
    with pytest.raises(FileExistsError):
        store.rename("A", "B")
    assert store.read("A") == "Inhalt A"
    assert store.read("B") == "Inhalt B"


def test_rename_missing_collection_raises(store):
    with pytest.raises(FileNotFoundError):
        store.rename("Fehlt", "Neu")
    assert store.list() == []


# -- front matter -----------------------------------------------------------

def test_front_matter_once_in_vault_mode(vault):
    vault.append("A", "eins", when=WHEN)
    vault.append("A", "zwei", when=WHEN)
    heading = "## 2026-12-19T14:03:22\n\n"
    assert vault.read("A") == f"{FRONT_MATTER}{heading}eins\n\n{heading}zwei\n"


def test_front_matter_once_after_get_or_create(vault):
    vault.get_or_create("A")
    vault.append("A", "eins", when=WHEN)
    content = vault.read("A")
    assert content.startswith("---\ntags: [blitztext, sammlung]\n")
    assert content.count("herkunft: eigen") == 1


def test_existing_vault_note_gets_no_front_matter(vault):
    vault.write("A", "Eigene Notiz\n")
    vault.append("A", "eins", when=WHEN)
    assert vault.read("A") == "Eigene Notiz\n\n## 2026-12-19T14:03:22\n\neins\n"


def test_no_front_matter_in_local_mode(store):
    store.get_or_create("A")
    assert store.read("A") == ""
    store.append("A", "eins", when=WHEN)
    assert store.read("A").startswith("## ")


# -- saving and permissions -------------------------------------------------

def test_local_files_and_folders_are_private(tmp_path, umask_022):
    store = CollectionStore(tmp_path / "Notizen" / "Sammlungen")
    store.append("A", "Text")
    store.write("B", "Text")
    store.get_or_create("C")
    assert _mode(tmp_path / "Notizen") == 0o700
    assert _mode(store.root) == 0o700
    assert [_mode(item.path) for item in store.list()] == [0o600] * 3


def test_vault_uses_normal_permissions(vault, umask_022):
    vault.append("A", "Text")
    vault.write("B", "Text")
    assert _mode(vault.root) == 0o755
    assert [_mode(item.path) for item in vault.list()] == [0o644] * 2


@pytest.mark.parametrize("mode", [0o600, 0o640, 0o664])
def test_write_keeps_permissions(vault, umask_022, mode):
    path = vault.append("A", "Text")
    path.chmod(mode)
    vault.write("A", "neu")
    assert vault.read("A") == "neu"
    assert _mode(path) == mode


def test_failed_write_keeps_old_content_and_leaves_no_temp_file(store, monkeypatch):
    store.write("A", "alt")

    def fail(*args, **kwargs):
        raise OSError("disk error")

    monkeypatch.setattr(note_collections.os, "replace", fail)
    with pytest.raises(OSError, match="disk error"):
        store.write("A", "neu")
    assert store.read("A") == "alt"
    assert _files(store.root) == ["A.md"]


def test_write_preserves_text_exactly(store):
    text = "Zeile\r\nzwei\n\n  Ümläute 😀"
    store.write("A", text)
    assert store.read("A") == text


# -- editor save with conflict check ----------------------------------------

def test_write_with_matching_expected_text(store):
    store.append("A", "eins", when=WHEN)
    store.write("A", "bearbeitet\r\n", expected=store.read("A"))
    assert store.read("A") == "bearbeitet\r\n"
    # The text just saved is the expected text of the next save.
    store.write("A", "noch einmal", expected="bearbeitet\r\n")
    assert store.read("A") == "noch einmal"


def test_write_conflict_keeps_the_new_dictation(store):
    store.append("A", "eins", when=WHEN)
    loaded = store.read("A")
    store.append("A", "neues Diktat", when=WHEN)
    current = store.read("A")
    with pytest.raises(CollectionConflict) as caught:
        store.write("A", "bearbeitet", expected=loaded)
    assert isinstance(caught.value, RuntimeError)
    assert caught.value.name == "A"
    assert caught.value.current == current
    # Messages end up in logs, dictated text must not.
    assert "neues Diktat" not in str(caught.value)
    assert store.read("A") == current
    assert _files(store.root) == ["A.md"]
    store.write("A", "zusammengeführt", expected=caught.value.current)
    assert store.read("A") == "zusammengeführt"


def test_expected_text_is_compared_after_taking_the_lock(store, monkeypatch):
    store.write("A", "alt")
    real_flock = note_collections.fcntl.flock

    def flock_after_other_writer(fd, operation):
        # Another process finishes its append while this save waits for the lock.
        real_flock(fd, operation)
        with open(store.root / "A.md", "a", encoding="utf-8") as stream:
            stream.write(" und neu")

    monkeypatch.setattr(note_collections.fcntl, "flock", flock_after_other_writer)
    with pytest.raises(CollectionConflict) as caught:
        store.write("A", "bearbeitet", expected="alt")
    assert caught.value.current == "alt und neu"
    assert store.read("A") == "alt und neu"


def test_empty_expected_text_is_checked_too(store):
    store.write("A", "Inhalt")
    with pytest.raises(CollectionConflict):
        store.write("A", "neu", expected="")
    assert store.read("A") == "Inhalt"


def test_missing_file_counts_as_empty_for_expected_text(store):
    with pytest.raises(CollectionConflict) as caught:
        store.write("Weg", "bearbeitet", expected="früherer Inhalt")
    assert caught.value.current == ""
    assert store.list() == []
    store.write("Weg", "neu", expected="")
    assert store.read("Weg") == "neu"


def test_write_without_expected_text_replaces_unconditionally(store):
    store.append("A", "eins")
    store.write("A", "neu")
    assert store.read("A") == "neu"


# -- Obsidian link ----------------------------------------------------------

def test_obsidian_uri_is_encoded(tmp_path):
    vault = CollectionStore(tmp_path / "Mein Vault", vault=True)
    uri = vault.obsidian_uri("Über uns & mehr")
    prefix = "obsidian://open?path="
    assert uri.startswith(prefix)
    value = uri.removeprefix(prefix)
    assert "Mein%20Vault%2F%C3%9Cber%20uns%20%26%20mehr.md" in value
    assert "/" not in value
    assert unquote(value) == str(vault.root / "Über uns & mehr.md")


def test_no_obsidian_uri_in_local_mode(store):
    assert store.obsidian_uri("A") is None


# -- settings ---------------------------------------------------------------

def test_store_from_local_settings(tmp_path):
    store = store_from_settings(FeatureSettings(collections_local_dir=str(tmp_path / "lokal")))
    assert store.root == tmp_path / "lokal"
    assert store.root.is_dir()
    assert store.vault is False


def _vault_settings(folder: Path) -> FeatureSettings:
    return FeatureSettings(
        collections_backend="vault",
        collections_vault_dir=str(folder),
        collections_vault_subdir="60_Notizen/Blitztext",
    )


def test_store_from_vault_settings(tmp_path):
    (tmp_path / "vault").mkdir()
    store = store_from_settings(_vault_settings(tmp_path / "vault"))
    assert store.root == tmp_path / "vault" / "60_Notizen" / "Blitztext"
    assert store.root.is_dir()
    assert store.vault is True


def test_missing_vault_is_reported_and_not_created(tmp_path):
    folder = tmp_path / "Tippfehler" / "vault"
    with pytest.raises(FileNotFoundError, match="vault folder does not exist") as caught:
        store_from_settings(_vault_settings(folder))
    assert caught.value.filename == str(folder)
    assert list(tmp_path.iterdir()) == []


def test_vault_path_that_is_a_file_is_reported(tmp_path):
    (tmp_path / "vault").write_text("x", encoding="utf-8")
    with pytest.raises(FileNotFoundError, match="vault folder does not exist"):
        store_from_settings(_vault_settings(tmp_path / "vault"))


def test_vault_that_disappears_later_is_not_recreated(tmp_path):
    folder = tmp_path / "vault"
    folder.mkdir()
    store = store_from_settings(_vault_settings(folder))
    folder.rename(tmp_path / "weg")
    for call in (
        lambda: store.append("A", "Text"),
        lambda: store.write("A", "Text"),
        lambda: store.get_or_create("A"),
        store.list,
    ):
        with pytest.raises(FileNotFoundError, match="vault folder does not exist"):
            call()
    assert not folder.exists()


def test_missing_vault_subfolder_is_created_again(tmp_path):
    folder = tmp_path / "vault"
    folder.mkdir()
    store = store_from_settings(_vault_settings(folder))
    store.root.rmdir()
    assert store.list() == []
    store.append("A", "Text")
    assert [item.name for item in store.list()] == ["A"]


@pytest.mark.parametrize("folder", ["~/Notizen", "Notizen"])
def test_home_and_relative_folders_resolve_below_home(tmp_path, monkeypatch, folder):
    monkeypatch.setenv("HOME", str(tmp_path))
    store = store_from_settings(FeatureSettings(collections_local_dir=folder))
    assert store.root == tmp_path / "Notizen"

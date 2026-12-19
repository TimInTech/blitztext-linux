"""Named dictation collections: one Markdown file per collection (Qt-free).

Interface and file format: docs/architecture/feature-wave-2026-12.md.

Errors are raised, not swallowed, so that the UI can keep a dictation that could
not be stored: ``ValueError`` for a name or symlink that leaves the collection
folder, ``FileExistsError`` for a rename collision, ``FileNotFoundError`` for a
missing collection or vault folder, ``CollectionConflict`` for an editor save
based on outdated text, other ``OSError`` for file system problems.
"""
from __future__ import annotations

import errno
import fcntl
import logging
import os
import re
import stat
import unicodedata
import uuid
from contextlib import contextmanager
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import Iterator
from urllib.parse import quote

from app.feature_settings import FeatureSettings

logger = logging.getLogger("blitztext.collections")

DEFAULT_COLLECTION = "Diktat"
MAX_NAME_CHARS = 80
# File names are limited to 255 bytes; leave room for ".md" and sync suffixes.
MAX_NAME_BYTES = 200

_SUFFIX = ".md"
_SEPARATORS = re.compile(r"[/\\]")
# Separators plus characters that Windows rejects (a synced vault may be opened there).
_UNSAFE_CHARS = re.compile(r'[/\\<>:"|?*]+')
_CONTROL_CATEGORIES = frozenset({"Cc", "Cf", "Cs", "Zl", "Zp"})
_RESERVED_NAMES = frozenset(
    {"con", "prn", "aux", "nul"}
    | {f"{device}{number}" for device in ("com", "lpt") for number in range(1, 10)}
)


@dataclass(frozen=True)
class Collection:
    name: str
    path: Path


class CollectionConflict(RuntimeError):
    """The collection no longer has the text the editor started from."""

    def __init__(self, name: str, current: str) -> None:
        # The content stays out of the message, which may end up in a log.
        super().__init__(f"collection changed since it was loaded: {name!r}")
        self.name = name
        self.current = current


def sanitize_name(name: str) -> str:
    """Turn any text into a file-system safe collection name."""
    text = unicodedata.normalize("NFC", name)
    text = "".join(" " if unicodedata.category(c) in _CONTROL_CATEGORIES else c for c in text)
    text = " ".join(_UNSAFE_CHARS.sub("-", text).split()).strip(" .-")
    if text.split(".")[0].rstrip().casefold() in _RESERVED_NAMES:
        text = f"_{text}"
    text = text[:MAX_NAME_CHARS].encode("utf-8")[:MAX_NAME_BYTES].decode("utf-8", "ignore")
    return text.rstrip(" .-") or DEFAULT_COLLECTION


def _front_matter(created: datetime) -> str:
    return (
        "---\n"
        "tags: [blitztext, sammlung]\n"
        f"erstellt: {created.date().isoformat()}\n"
        "herkunft: eigen\n"
        "---\n\n"
    )


class CollectionStore:
    def __init__(self, root: Path, *, vault: bool = False) -> None:
        self.root = Path(root)
        self.vault = vault
        # Set by store_from_settings: this folder must exist and is never created.
        self._vault_dir: Path | None = None

    # -- paths ------------------------------------------------------------
    @property
    def _new_file_mode(self) -> int:
        # Vault files get the usual umask-based mode (Obsidian, Syncthing).
        return 0o666 if self.vault else 0o600

    def _require_vault_dir(self) -> None:
        if self._vault_dir is not None and not self._vault_dir.is_dir():
            raise FileNotFoundError(errno.ENOENT, "vault folder does not exist", str(self._vault_dir))

    def _ensure_root(self) -> None:
        if self._vault_dir is not None:
            self._require_vault_dir()
            # No parents=True: a vault that disappears right now must not be recreated.
            for path in reversed((self.root, *self.root.parents)):
                if self._vault_dir in path.parents:
                    path.mkdir(exist_ok=True)
            return
        if self.vault:
            self.root.mkdir(parents=True, exist_ok=True)
            return
        # mkdir(parents=True) would create the parents with default permissions.
        missing = [path for path in (self.root, *self.root.parents) if not path.exists()]
        for path in reversed(missing):
            path.mkdir(mode=0o700, exist_ok=True)

    def _inside_root(self, path: Path) -> Path | None:
        """Resolve symlinks; None when the real file is not below root."""
        root = Path(os.path.realpath(self.root))
        target = Path(os.path.realpath(path))
        return target if root in target.parents else None

    def _locate(self, name: str) -> tuple[Collection, Path]:
        """Return the collection and the real file behind it (always below root)."""
        parts = [part.strip() for part in _SEPARATORS.split(name)]
        if ".." in parts or (len(parts) > 1 and not parts[0]):
            raise ValueError(f"collection name leaves the collection folder: {name!r}")
        # A listed file keeps its own name even if sanitize_name would change it
        # (created in Obsidian, or decomposed umlauts from macOS).
        listed = (
            len(_SEPARATORS.split(name)) == 1
            and name != ""
            and not name.startswith(".")
            and os.path.isfile(self.root / f"{name}{_SUFFIX}")
        )
        stem = name if listed else sanitize_name(name)
        path = self.root / f"{stem}{_SUFFIX}"
        target = self._inside_root(path)
        if target is None:
            raise ValueError(f"collection points outside the collection folder: {stem!r}")
        return Collection(stem, path), target

    # -- locking ----------------------------------------------------------
    @contextmanager
    def _locked(self) -> Iterator[None]:
        """Serialize changes across threads and processes.

        Without this an append could write to the old inode while an editor save
        replaces the file, and the dictation would be lost. The lock is taken on
        the folder itself, so no lock file shows up in a synced vault.
        """
        self._ensure_root()
        fd = os.open(self.root, os.O_RDONLY | os.O_DIRECTORY)
        try:
            try:
                fcntl.flock(fd, fcntl.LOCK_EX)
            except OSError:
                # Some network file systems cannot lock; O_APPEND still keeps blocks whole.
                logger.warning("Collection folder cannot be locked", exc_info=True)
            yield
        finally:
            os.close(fd)

    # -- public interface -------------------------------------------------
    def list(self) -> list[Collection]:
        try:
            names = os.listdir(self.root)
        except FileNotFoundError:
            self._require_vault_dir()
            return []
        found = []
        for filename in names:
            path = self.root / filename
            if filename.startswith(".") or not filename.endswith(_SUFFIX):
                continue
            # A backslash in a name is a path separator elsewhere; _locate rejects it too.
            if "\\" in filename or not path.is_file() or self._inside_root(path) is None:
                continue
            found.append(Collection(filename.removesuffix(_SUFFIX), path))
        return sorted(found, key=lambda item: (item.name.casefold(), item.name))

    def get_or_create(self, name: str) -> Collection:
        collection, target = self._locate(name)
        if not target.is_file():
            self._append(target, "", datetime.now())
        return collection

    def rename(self, old: str, new: str) -> Collection:
        source, source_target = self._locate(old)
        renamed, _ = self._locate(new)
        if not source_target.is_file():
            raise FileNotFoundError(errno.ENOENT, "collection does not exist", str(source.path))
        if renamed.path == source.path:
            return source
        with self._locked():
            if os.path.lexists(renamed.path):
                raise FileExistsError(errno.EEXIST, "collection already exists", str(renamed.path))
            os.rename(source.path, renamed.path)
        return renamed

    def append(self, name: str, text: str, *, when: datetime | None = None) -> Path:
        """Add one block at the end; blank text changes nothing."""
        collection, target = self._locate(name)
        body = text.strip()
        if body:
            stamp = when or datetime.now().astimezone()
            self._append(target, f"## {stamp.isoformat(timespec='seconds')}\n\n{body}\n", stamp)
        return collection.path

    def _append(self, target: Path, block: str, created: datetime) -> None:
        flags = os.O_RDWR | os.O_CREAT | os.O_APPEND | os.O_NOFOLLOW
        with self._locked():
            fd = os.open(target, flags, self._new_file_mode)
            try:
                size = os.fstat(fd).st_size
                prefix = ""
                if size == 0:
                    prefix = _front_matter(created) if self.vault else ""
                elif block:
                    # Keep one blank line before the block, also after an editor save.
                    tail = os.pread(fd, 2, max(0, size - 2))
                    prefix = "" if tail == b"\n\n" else "\n" if tail.endswith(b"\n") else "\n\n"
                data = (prefix + block).encode("utf-8")
                if data and os.write(fd, data) != len(data):
                    raise OSError(errno.ENOSPC, "dictation was only partly written", str(target))
            finally:
                os.close(fd)

    def read(self, name: str) -> str:
        _, target = self._locate(name)
        return target.read_bytes().decode("utf-8")

    def write(self, name: str, text: str, *, expected: str | None = None) -> None:
        """Replace the whole file atomically; the text is stored as given.

        ``expected`` is the text returned by the last ``read`` (or stored by the
        last ``write``). If the file differs by now, nothing is written and
        ``CollectionConflict`` carries the current text. A missing file counts
        as empty.
        """
        collection, target = self._locate(name)
        data = text.encode("utf-8")
        with self._locked():
            if expected is not None:
                try:
                    current = target.read_bytes().decode("utf-8")
                except FileNotFoundError:
                    current = ""
                if current != expected:
                    raise CollectionConflict(collection.name, current)
            try:
                mode = stat.S_IMODE(os.stat(target).st_mode)
            except FileNotFoundError:
                mode = None
            tmp = target.parent / f".{uuid.uuid4().hex}.tmp"
            fd = os.open(
                tmp,
                os.O_WRONLY | os.O_CREAT | os.O_EXCL,
                self._new_file_mode if mode is None else 0o600,
            )
            try:
                with os.fdopen(fd, "wb") as stream:
                    stream.write(data)
                    stream.flush()
                    if mode is not None:
                        os.fchmod(stream.fileno(), mode)
                    os.fsync(stream.fileno())
                os.replace(tmp, target)
            except BaseException:
                tmp.unlink(missing_ok=True)
                raise

    def obsidian_uri(self, name: str) -> str | None:
        if not self.vault:
            return None
        collection, _ = self._locate(name)
        # Not resolved: Obsidian matches the path against the vault folder as opened.
        path = os.path.abspath(collection.path)
        return "obsidian://open?path=" + quote(os.fsencode(path), safe="")


def store_from_settings(settings: FeatureSettings) -> CollectionStore:
    """Open the configured folder and create it when missing.

    The vault folder itself must exist (``FileNotFoundError`` otherwise): a typo
    or an unmounted drive must not produce a second, empty vault.
    """
    vault_dir = settings.collections_vault_dir.strip()
    vault = settings.collections_backend == "vault" and bool(vault_dir)
    local_dir = settings.collections_local_dir.strip() or FeatureSettings().collections_local_dir
    folder = os.path.expanduser(vault_dir if vault else local_dir)
    # Joining with home keeps absolute paths and anchors relative ones; the
    # service runs from the checkout, where transcripts must never end up.
    root = Path.home() / folder
    if vault:
        store = CollectionStore(root / settings.collections_vault_subdir, vault=True)
        store._vault_dir = root
    else:
        store = CollectionStore(root)
    store._ensure_root()
    return store

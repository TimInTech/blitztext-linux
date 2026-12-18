"""Private dictation history. JSON is the commit marker for immutable WAV data."""
import fcntl
import json
import math
import os
import re
import stat
import struct
import time
import uuid
import wave
from contextlib import contextmanager
from io import BytesIO

from .tts_cache import runtime_dir


@contextmanager
def _locked():
    flags = os.O_DIRECTORY | os.O_NOFOLLOW
    parent = os.open(runtime_dir(), flags)
    try:
        try:
            os.mkdir("dictation-cache", 0o700, dir_fd=parent)
        except FileExistsError:
            pass
        fd = os.open("dictation-cache", flags, dir_fd=parent)
    finally:
        os.close(parent)
    try:
        info = os.fstat(fd)
        if info.st_uid != os.getuid() or stat.S_IMODE(info.st_mode) != 0o700:
            raise PermissionError("Unsafe cache directory")
        fcntl.flock(fd, fcntl.LOCK_EX)
        yield fd
    finally:
        os.close(fd)


def _write(fd, name, data):
    tmp = uuid.uuid4().hex + ".tmp"
    handle = os.open(tmp, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600, dir_fd=fd)
    try:
        with os.fdopen(handle, "wb") as stream:
            stream.write(data)
        os.replace(tmp, name, src_dir_fd=fd, dst_dir_fd=fd)
    except BaseException:
        os.unlink(tmp, dir_fd=fd)
        raise


def _read(fd, name):
    info = os.stat(name, dir_fd=fd, follow_symlinks=False)
    if (not stat.S_ISREG(info.st_mode) or info.st_nlink != 1
            or info.st_uid != os.getuid() or stat.S_IMODE(info.st_mode) != 0o600):
        raise ValueError("Unsafe file")
    with os.fdopen(os.open(name, os.O_RDONLY | os.O_NOFOLLOW, dir_fd=fd), "rb") as stream:
        return stream.read()


def _validate_wav(data):
    with wave.open(BytesIO(data)) as audio:
        frames = audio.getnframes()
        size = frames * audio.getnchannels() * audio.getsampwidth()
        if not size or size > len(data) or len(audio.readframes(frames)) != size:
            raise ValueError("Incomplete audio")


def _encode(meta):
    for key in ("mode", "language", "backend", "status", "raw_transcript", "result"):
        if key in ("raw_transcript", "result") and meta.get(key) is None:
            continue
        if not isinstance(meta[key], str):
            raise ValueError(key)
    if not math.isfinite(meta["time"]):
        raise ValueError("Invalid timestamp")
    return json.dumps(meta).encode()


def _load_meta(fd, key):
    """Metadata only: listing and pruning must not read every WAV into memory."""
    if not isinstance(key, str) or not re.fullmatch("[0-9a-f]{32}", key):
        return None
    try:
        meta = json.loads(_read(fd, key + ".json"))
        if meta["id"] != key:
            return None
        _encode(meta)
        info = os.stat(key + ".wav", dir_fd=fd, follow_symlinks=False)
        if (not stat.S_ISREG(info.st_mode) or info.st_uid != os.getuid()
                or info.st_nlink != 1 or stat.S_IMODE(info.st_mode) != 0o600):
            return None
        # Cheap header check; the full validation happens when the audio is read.
        with os.fdopen(os.open(key + ".wav", os.O_RDONLY | os.O_NOFOLLOW, dir_fd=fd), "rb") as stream:
            head = stream.read(12)
        if len(head) < 12 or head[:4] != b"RIFF" or head[8:12] != b"WAVE":
            return None
        return meta, info.st_size
    except (OSError, ValueError, TypeError, KeyError, RecursionError):
        return None


def _load(fd, key):
    entry = _load_meta(fd, key)
    if entry is None:
        return None
    try:
        meta = entry[0]
        data = _read(fd, key + ".wav")
        _validate_wav(data)
        return meta, data
    except (OSError, ValueError, TypeError, KeyError, wave.Error, EOFError,
            struct.error, OverflowError, RecursionError, RuntimeError):
        return None


def _entries(fd):
    items = []
    for name in os.listdir(fd):
        if name.endswith(".json") and (entry := _load_meta(fd, name[:-5])):
            items.append({**entry[0], "_size": entry[1]})
    return sorted(items, key=lambda item: item["time"], reverse=True)


def _public(items):
    return [{k: v for k, v in item.items() if k != "_size"} for item in items]


def _remove(fd, key):
    for suffix in (".json", ".wav"):
        try:
            os.unlink(key + suffix, dir_fd=fd)
        except FileNotFoundError:
            pass


MAX_ENTRIES = 20
MAX_AGE_SECONDS = 24 * 3600
# The cache lives on tmpfs (RAM): bound it so long recordings cannot fill memory.
MAX_BYTES = 256 * 1024 * 1024


def _remove_orphans(fd, keep):
    """Drop leftovers of interrupted writes: temp files and WAV data without JSON.

    Only regular files are touched; anything else is left alone.
    """
    names = set(os.listdir(fd))
    for name in names:
        stem, _, suffix = name.rpartition(".")
        orphan = suffix == "tmp" or (suffix == "wav" and stem + ".json" not in names)
        if not orphan:
            continue
        try:
            if stat.S_ISREG(os.stat(name, dir_fd=fd, follow_symlinks=False).st_mode):
                os.unlink(name, dir_fd=fd)
        except OSError:
            pass


def _prune(fd):
    cutoff = time.time() - MAX_AGE_SECONDS
    total = 0
    keep = set()
    for index, item in enumerate(_entries(fd)):
        total += item["_size"]
        if index >= MAX_ENTRIES or item["time"] <= cutoff or total > MAX_BYTES:
            _remove(fd, item["id"])
        else:
            keep.add(item["id"])
    _remove_orphans(fd, keep)


class DictationCache:
    """Pass the live BlitztextConfig. Disabled history still allows erasure."""

    def __init__(self, config):
        self.config = config

    def put(self, wav, *, mode, language, backend, status="pending",
            raw_transcript=None, result=None):
        if not self.config.dictation_cache_enabled:
            return None
        _validate_wav(wav)
        with _locked() as fd:
            key = uuid.uuid4().hex
            meta = dict(id=key, time=time.time(), mode=mode, language=language,
                        backend=backend, status=status, raw_transcript=raw_transcript,
                        result=result)
            encoded = _encode(meta)
            _write(fd, key + ".wav", wav)
            try:
                _write(fd, key + ".json", encoded)
            except BaseException:
                os.unlink(key + ".wav", dir_fd=fd)
                raise
            _prune(fd)
            return key

    def get(self, key):
        """Return (metadata, WAV bytes) or None."""
        if self.config.dictation_cache_enabled:
            with _locked() as fd:
                _prune(fd)
                return _load(fd, key)

    def list(self):
        if not self.config.dictation_cache_enabled:
            return []
        with _locked() as fd:
            _prune(fd)
            return _public(_entries(fd))

    def update(self, key, **changes):
        if not self.config.dictation_cache_enabled or changes.keys() - {
                "status", "raw_transcript", "result"}:
            return False
        with _locked() as fd:
            _prune(fd)
            if entry := _load_meta(fd, key):
                _write(fd, key + ".json", _encode({**entry[0], **changes}))
                return True
            return False

    def delete(self, key):
        with _locked() as fd:
            if _load(fd, key):
                _remove(fd, key)
                return True
            return False

    def prune(self):
        with _locked() as fd:
            _prune(fd)

    def clear(self):
        with _locked() as fd:
            for item in _entries(fd):
                _remove(fd, item["id"])
            _remove_orphans(fd, set())

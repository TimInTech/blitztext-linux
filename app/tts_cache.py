"""Content-addressed cache for synthesized read-aloud audio.

Read aloud and audio export share one generation path: every text segment is
looked up by a key built from its normalized text and all synthesis
parameters (provider, voice, speed, model, engine version). A segment is only
synthesized when its key is missing; concurrent requests for the same key wait
for the single in-flight synthesis instead of starting a second one.

The cache lives in the user's runtime directory (``/run/user/<uid>``, the
usual ``$XDG_RUNTIME_DIR``: a per-user tmpfs that is cleared on logout), is
private to the user (0700/0600) and is size-limited (LRU by mtime).
This module is Qt-free so it can be tested without a display.
"""
from __future__ import annotations

import hashlib
import json
import logging
import os
import re
import shutil
import stat
import tempfile
import threading
import wave
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Callable, Optional

log = logging.getLogger(__name__)

CACHE_FORMAT_VERSION = 1
DEFAULT_MAX_BYTES = 256 * 1024 * 1024
MAX_SEGMENT_CHARS = 1200
_KEY_RE = re.compile(r"^[0-9a-f]{64}$")
_COPY_CHUNK_FRAMES = 65536


class SynthesisCancelled(Exception):
    """Raised inside a synthesis callback when the request was cancelled."""


class TtsCacheError(Exception):
    """Raised when synthesized audio cannot be stored in the cache."""


# ---------------------------------------------------------------------------
# Text segmentation
# ---------------------------------------------------------------------------

@dataclass(frozen=True)
class Segment:
    """One synthesis unit. ``start``/``end`` are offsets into the source text."""

    text: str
    start: int
    end: int


_PARAGRAPH_BREAK = re.compile(r"\n[ \t]*\n+")
_LINE_ENDS_SENTENCE = re.compile(r"[.!?:;…)\]\"'»«“”]\s*$")
_LINE_STARTS_ITEM = re.compile(r"^\s*(?:[-*•–]|\d+[.)])\s")
_SENTENCE_END = re.compile(r"(?<=[.!?…])[\"'»«“”)\]]*\s+")


def normalize_text(text: str) -> str:
    """Collapse all whitespace runs so layout-only edits keep the same key."""
    return " ".join(text.split())


def _paragraph_spans(text: str) -> list[tuple[int, int]]:
    blocks: list[tuple[int, int]] = []
    pos = 0
    for match in _PARAGRAPH_BREAK.finditer(text):
        blocks.append((pos, match.start()))
        pos = match.end()
    blocks.append((pos, len(text)))

    spans: list[tuple[int, int]] = []
    for start, end in blocks:
        cur = start
        line_start = start
        nl = text.find("\n", start, end)
        while nl != -1:
            line = text[line_start:nl]
            next_end = text.find("\n", nl + 1, end)
            next_line = text[nl + 1: next_end if next_end != -1 else end]
            # Hard-wrapped prose stays one paragraph; sentence ends and list
            # items start a new one.
            if _LINE_ENDS_SENTENCE.search(line) or _LINE_STARTS_ITEM.match(next_line):
                spans.append((cur, nl))
                cur = nl + 1
            line_start = nl + 1
            nl = next_end
        spans.append((cur, end))
    return spans


def _strip_span(text: str, start: int, end: int) -> Optional[tuple[int, int]]:
    while start < end and text[start].isspace():
        start += 1
    while end > start and text[end - 1].isspace():
        end -= 1
    return (start, end) if start < end else None


def _split_long_span(text: str, start: int, end: int, max_chars: int) -> list[tuple[int, int]]:
    if end - start <= max_chars:
        return [(start, end)]
    # Sentence boundaries inside the span (absolute offsets of sentence starts).
    cuts = [start] + [start + m.end() for m in _SENTENCE_END.finditer(text[start:end])] + [end]
    pieces: list[tuple[int, int]] = []
    piece_start = start
    for idx in range(1, len(cuts)):
        sentence_end = cuts[idx]
        if sentence_end - piece_start <= max_chars:
            continue
        prev = cuts[idx - 1]
        if prev > piece_start:
            pieces.append((piece_start, prev))
            piece_start = prev
        # A single sentence that is still too long is cut at whitespace.
        while sentence_end - piece_start > max_chars:
            hard = text.rfind(" ", piece_start, piece_start + max_chars)
            if hard <= piece_start:
                hard = piece_start + max_chars
            pieces.append((piece_start, hard))
            piece_start = hard
    if piece_start < end:
        pieces.append((piece_start, end))
    return pieces


def split_segments(text: str, max_chars: int = MAX_SEGMENT_CHARS) -> list[Segment]:
    """Split text into paragraph-sized segments with source offsets.

    Editing one paragraph changes only that segment's key, so the rest of a
    long text stays cached.
    """
    segments: list[Segment] = []
    for para_start, para_end in _paragraph_spans(text):
        for piece_start, piece_end in _split_long_span(text, para_start, para_end, max_chars):
            stripped = _strip_span(text, piece_start, piece_end)
            if stripped is None:
                continue
            start, end = stripped
            normalized = normalize_text(text[start:end])
            if normalized:
                segments.append(Segment(normalized, start, end))
    return segments


# ---------------------------------------------------------------------------
# Cache keys
# ---------------------------------------------------------------------------

@dataclass(frozen=True)
class TtsParams:
    """Every parameter that changes the synthesized audio."""

    provider: str
    voice: str
    speed: float
    model: str = ""
    engine: str = ""

    def fingerprint(self) -> str:
        data = asdict(self)
        data["speed"] = round(float(self.speed), 4)
        return json.dumps(data, sort_keys=True, ensure_ascii=False)


def segment_key(text: str, params: TtsParams) -> str:
    payload = f"v{CACHE_FORMAT_VERSION}\0{params.fingerprint()}\0{normalize_text(text)}"
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()


def piper_engine_id(model_path: str) -> str:
    """Identify a Piper voice by file identity so a replaced model invalidates the cache."""
    parts = ["piper"]
    for candidate in (model_path, f"{model_path}.json"):
        try:
            stat = os.stat(candidate)
        except OSError:
            continue
        parts.append(f"{stat.st_size}:{stat.st_mtime_ns}")
    return "|".join(parts)


# ---------------------------------------------------------------------------
# WAV helpers
# ---------------------------------------------------------------------------

def _copy_frames(src: wave.Wave_read, dst: wave.Wave_write) -> None:
    while True:
        frames = src.readframes(_COPY_CHUNK_FRAMES)
        if not frames:
            break
        dst.writeframes(frames)


def rewrite_wav(src: str | Path, dst: str | Path) -> None:
    """Copy a WAV file with a correct header.

    Streamed WAV responses may announce an unknown data size; rewriting fixes
    the header so durations and seeking are exact.
    """
    with wave.open(str(src), "rb") as reader, wave.open(str(dst), "wb") as writer:
        writer.setnchannels(reader.getnchannels())
        writer.setsampwidth(reader.getsampwidth())
        writer.setframerate(reader.getframerate())
        _copy_frames(reader, writer)


def wav_duration_ms(path: str | Path) -> int:
    try:
        with wave.open(str(path), "rb") as reader:
            rate = reader.getframerate()
            return int(reader.getnframes() * 1000 / rate) if rate else 0
    except (OSError, EOFError, wave.Error):
        return 0


def concat_wavs(paths: list[str], dst: str | Path) -> None:
    """Join WAV files of identical format into one file."""
    if not paths:
        raise ValueError("no audio segments")
    params: Optional[tuple[int, int, int]] = None
    with wave.open(str(dst), "wb") as writer:
        for path in paths:
            with wave.open(str(path), "rb") as reader:
                current = (reader.getnchannels(), reader.getsampwidth(), reader.getframerate())
                if params is None:
                    params = current
                    writer.setnchannels(current[0])
                    writer.setsampwidth(current[1])
                    writer.setframerate(current[2])
                elif current != params:
                    raise ValueError("audio segments use different formats")
                _copy_frames(reader, writer)


def trim_wav(src: str | Path, offset_ms: int, dst: str | Path) -> None:
    """Write the part of ``src`` that starts at ``offset_ms``."""
    with wave.open(str(src), "rb") as reader, wave.open(str(dst), "wb") as writer:
        rate = reader.getframerate()
        frame = min(reader.getnframes(), max(0, int(offset_ms * rate / 1000)))
        writer.setnchannels(reader.getnchannels())
        writer.setsampwidth(reader.getsampwidth())
        writer.setframerate(rate)
        reader.setpos(frame)
        _copy_frames(reader, writer)


# ---------------------------------------------------------------------------
# Cache
# ---------------------------------------------------------------------------

USER_RUNTIME_BASE = Path("/run/user")


def _is_private_dir(path: Path) -> bool:
    """True for a real directory (no symlink) owned by us without group/other access."""
    try:
        info = os.lstat(path)
    except OSError:
        return False
    return stat.S_ISDIR(info.st_mode) and info.st_uid == os.getuid() and not info.st_mode & 0o077


def runtime_dir() -> str:
    """Private per-user directory for temporary speech audio.

    Uses the systemd user runtime directory (``/run/user/<uid>``, which is what
    ``$XDG_RUNTIME_DIR`` points to on desktop sessions) after checking owner and
    mode. The environment value itself is not used as a path. Without such a
    directory a private folder in the system temp directory is used.
    """
    candidate = USER_RUNTIME_BASE / str(os.getuid())
    if _is_private_dir(candidate):
        return str(candidate)
    fallback = Path(tempfile.gettempdir()) / f"blitztext-linux-{os.getuid()}"
    try:
        fallback.mkdir(mode=0o700, exist_ok=True)
    except OSError:
        pass
    if _is_private_dir(fallback):
        return str(fallback)
    # Someone else owns or opened up the shared name: use a fresh private folder.
    return tempfile.mkdtemp(prefix="blitztext-linux-")


def default_cache_root() -> Path:
    return Path(runtime_dir()) / "blitztext-linux" / "tts-cache"


@dataclass
class CacheStats:
    hits: int = 0
    misses: int = 0
    created: int = 0
    joined: int = 0


class TtsAudioCache:
    """Thread-safe on-disk cache: one WAV file per segment key."""

    def __init__(self, root: str | Path, max_bytes: int = DEFAULT_MAX_BYTES) -> None:
        self.root = Path(root)
        self.max_bytes = int(max_bytes)
        self.stats = CacheStats()
        self._lock = threading.Lock()
        self._inflight: dict[str, threading.Event] = {}
        # Keys referenced by an open playlist; never evicted while pinned.
        self._pins: dict[str, int] = {}

    # -- paths ------------------------------------------------------------
    def _ensure_root(self) -> None:
        self.root.mkdir(parents=True, exist_ok=True, mode=0o700)
        try:
            os.chmod(self.root, 0o700)
        except OSError:
            pass

    def path_for(self, key: str) -> Path:
        if not _KEY_RE.match(key):
            raise ValueError("invalid cache key")
        return self.root / f"{key}.wav"

    # -- lookup -----------------------------------------------------------
    def contains(self, key: str) -> bool:
        return self.path_for(key).is_file()

    def get(self, key: str) -> Optional[Path]:
        """Return the cached file and mark it as recently used."""
        path = self.path_for(key)
        if not path.is_file():
            return None
        try:
            os.utime(path)
        except OSError:
            pass
        return path

    def put(self, key: str, src: str | Path) -> Path:
        self._ensure_root()
        target = self.path_for(key)
        fd, tmp_name = tempfile.mkstemp(prefix=".put-", suffix=".wav", dir=str(self.root))
        os.close(fd)
        try:
            try:
                rewrite_wav(src, tmp_name)
            except (wave.Error, EOFError) as exc:
                raise TtsCacheError(f"invalid WAV output: {exc}") from exc
            os.chmod(tmp_name, 0o600)
            os.replace(tmp_name, target)
        except BaseException:
            Path(tmp_name).unlink(missing_ok=True)
            raise
        self.prune(keep={key})
        return target

    def get_or_create(
        self,
        key: str,
        create: Callable[[str], None],
        cancelled: Callable[[], bool] = lambda: False,
    ) -> tuple[Path, bool]:
        """Return ``(path, from_cache)``; synthesize via ``create(output_path)`` on a miss.

        Concurrent callers for the same key wait for the running synthesis
        instead of starting another one.
        """
        while True:
            with self._lock:
                cached = self.get(key)
                if cached is not None:
                    self.stats.hits += 1
                    log.info("tts cache hit %s", key[:12])
                    return cached, True
                event = self._inflight.get(key)
                owner = event is None
                if owner:
                    event = threading.Event()
                    self._inflight[key] = event
                    self.stats.misses += 1
                    log.info("tts cache miss %s", key[:12])
                else:
                    self.stats.joined += 1
            if not owner:
                while not event.wait(0.1):
                    if cancelled():
                        raise SynthesisCancelled()
                continue  # re-check: hit, or retry after a failed owner
            return self._create(key, create, cancelled, event)

    def _create(
        self,
        key: str,
        create: Callable[[str], None],
        cancelled: Callable[[], bool],
        event: threading.Event,
    ) -> tuple[Path, bool]:
        work_dir: Optional[Path] = None
        try:
            self._ensure_root()
            work_dir = Path(tempfile.mkdtemp(prefix=".synth-", dir=str(self.root)))
            output = work_dir / "out.wav"
            create(str(output))
            # A finished synthesis is stored even if the caller cancelled in the
            # meantime: the audio is valid and a cloud request was already paid.
            if not output.is_file():
                raise TtsCacheError("synthesis produced no audio file")
            path = self.put(key, output)
            with self._lock:
                self.stats.created += 1
            log.info("tts synthesized %s", key[:12])
            return path, False
        finally:
            if work_dir is not None:
                shutil.rmtree(work_dir, ignore_errors=True)
            with self._lock:
                self._inflight.pop(key, None)
            event.set()

    # -- housekeeping -----------------------------------------------------
    def _entries(self) -> list[tuple[Path, os.stat_result]]:
        entries = []
        try:
            for path in self.root.glob("*.wav"):
                try:
                    entries.append((path, path.stat()))
                except OSError:
                    continue
        except OSError:
            pass
        return entries

    def size_bytes(self) -> int:
        return sum(info.st_size for _, info in self._entries())

    def pin(self, keys: list[str] | set[str]) -> None:
        """Protect keys of an open playlist from eviction (reference counted)."""
        with self._lock:
            for key in keys:
                self._pins[key] = self._pins.get(key, 0) + 1

    def unpin(self, keys: list[str] | set[str]) -> None:
        with self._lock:
            for key in keys:
                count = self._pins.get(key, 0) - 1
                if count > 0:
                    self._pins[key] = count
                else:
                    self._pins.pop(key, None)

    def prune(self, keep: frozenset[str] | set[str] = frozenset()) -> None:
        entries = self._entries()
        total = sum(info.st_size for _, info in entries)
        if total <= self.max_bytes:
            return
        with self._lock:
            protected = set(keep) | set(self._inflight) | set(self._pins)
        for path, info in sorted(entries, key=lambda item: item[1].st_mtime_ns):
            if total <= self.max_bytes:
                break
            if path.stem in protected:
                continue
            try:
                path.unlink()
                total -= info.st_size
            except OSError:
                pass

    def clear(self) -> None:
        for path, _ in self._entries():
            try:
                path.unlink()
            except OSError:
                pass


_shared_cache: Optional[TtsAudioCache] = None
_shared_lock = threading.Lock()


def shared_cache() -> TtsAudioCache:
    """Process-wide cache so reopened windows reuse audio and in-flight work."""
    global _shared_cache
    with _shared_lock:
        if _shared_cache is None:
            _shared_cache = TtsAudioCache(default_cache_root())
        return _shared_cache

"""Local audio import. Converted paths are valid only inside the context."""
import os
import re
import stat
import subprocess
import tempfile
from contextlib import contextmanager
from itertools import islice
from pathlib import Path

from .tts_cache import runtime_dir

MAX_FILES = 50
MAX_BYTES = 100 * 1024 * 1024
_FORMATS = {".ogg": "ogg", ".opus": "ogg", ".m4a": "mov", ".mp3": "mp3", ".wav": "wav"}

# Suffix added by browsers and file managers to a second copy: "name (1)".
_COPY = re.compile(r" \((\d+)\)$")
# WhatsApp file name patterns; sources and limits are listed in docs/audio-import.md.
_ANDROID = re.compile(r"(?:PTT|AUD)-(?P<date>\d{8})-WA(?P<number>\d+)", re.IGNORECASE)
_IOS = re.compile(
    r"(?:(?P<number>\d+)-)?AUDIO-(?P<year>\d{4})-(?P<month>\d\d)-(?P<day>\d\d)"
    r"-(?P<hour>\d\d)-(?P<minute>\d\d)-(?P<second>\d\d)", re.IGNORECASE)
_DOWNLOAD = re.compile(
    r"WhatsApp (?:Audio|Ptt) (?P<year>\d{4})-(?P<month>\d\d)-(?P<day>\d\d)"
    r" at (?P<hour>\d{1,2})\.(?P<minute>\d\d)\.(?P<second>\d\d)(?:\s*(?P<half>[AP]M))?",
    re.IGNORECASE)


def _check(path, info):
    if path.suffix.lower() not in _FORMATS or not stat.S_ISREG(info.st_mode):
        raise ValueError("Unsupported audio input")
    if info.st_size > MAX_BYTES:
        raise ValueError("Audio input too large")


def _inspect(path):
    # Only the file itself must not be a symlink; parent directories may be links.
    info = path.lstat()
    _check(path, info)
    return info


def _natural(name):
    """Natural order: "Audio 2" before "Audio 10"."""
    return [(0, int(part), "") if part.isdigit() else (1, 0, part.lower())
            for part in re.split(r"(\d+)", name)]


def _whatsapp_key(stem):
    """Return (date, has time, time, running number), or None for other names."""
    match = _ANDROID.fullmatch(stem)
    if match:
        # Android names carry no time of day, only a counter per date.
        return int(match["date"]), 0, 0, int(match["number"])
    match = _IOS.fullmatch(stem) or _DOWNLOAD.fullmatch(stem)
    if not match:
        return None
    fields = match.groupdict()
    hour = int(fields["hour"])
    if fields.get("half"):
        hour = hour % 12 + (12 if fields["half"].upper() == "PM" else 0)
    date = int(fields["year"] + fields["month"] + fields["day"])
    time = hour * 10000 + int(fields["minute"]) * 100 + int(fields["second"])
    return date, 1, time, int(fields.get("number") or 0)


def _sort_key(path, mtime_ns):
    """WhatsApp names chronologically first, then other names in natural order.

    The modification time only breaks ties, because copying often resets it.
    """
    stem, copy = path.stem, 0
    match = _COPY.search(stem)
    if match:
        stem, copy = stem[:match.start()], int(match[1])
    known = _whatsapp_key(stem)
    group = (0, known) if known else (1, _natural(stem))
    return *group, copy, _natural(path.suffix), mtime_ns


def _ordered(paths, errors):
    items = []
    for index, value in enumerate(islice(paths, MAX_FILES + 1)):
        path = Path(value)
        if index == MAX_FILES:
            errors.append((path, "File limit reached, remaining inputs skipped"))
            break
        try:
            items.append((path, _inspect(path).st_mtime_ns))
        except (OSError, ValueError, RuntimeError) as exc:
            errors.append((path, str(exc)))
    items.sort(key=lambda pair: _sort_key(*pair))
    return [path for path, _ in items]


def sort_inputs(paths):
    errors = []
    ordered = _ordered(paths, errors)
    if errors:
        raise ValueError(errors)
    return ordered


def dialog_filter(label="Audio"):
    """Name filter for a file dialog, for example "Audio (*.m4a *.ogg)"."""
    return f"{label} ({' '.join(f'*{suffix}' for suffix in sorted(_FORMATS))})"


@contextmanager
def to_wav(path):
    path = Path(path)
    original = _inspect(path)
    with tempfile.TemporaryDirectory(dir=runtime_dir()) as folder:
        output = Path(folder) / "audio.wav"
        output.touch(mode=0o600)
        fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
        try:
            info = os.fstat(fd)
            _check(path, info)
            if not os.path.samestat(info, original):
                raise ValueError("Audio input changed")
            subprocess.run([
                "ffmpeg", "-nostdin", "-v", "error", "-y", "-protocol_whitelist", "file",
                "-f", _FORMATS[path.suffix.lower()], "-i", f"/proc/self/fd/{fd}",
                "-map", "0:a:0", "-ac", "1", "-ar", "16000", "-c:a", "pcm_s16le", str(output),
            ], pass_fds=(fd,), capture_output=True, check=True, timeout=300)
        finally:
            os.close(fd)
        if not output.stat().st_size:
            raise ValueError("Empty conversion")
        yield output


def merge_transcripts(parts):
    return "\n\n".join(part.strip() for part in parts if part.strip())


def import_audio(paths, transcribe):
    """Return merged text and (input path, error message) pairs."""
    errors = []
    parts = []
    for path in _ordered(paths, errors):
        try:
            with to_wav(path) as wav:
                parts.append(transcribe(wav).strip())
        except Exception as exc:
            errors.append((path, str(exc) or type(exc).__name__))
    return merge_transcripts(parts), errors

"""Store an API key in the user's private ``secrets.env`` without manual file editing.

``run.sh`` sources this file at start, so a key saved here is also available to the
service. The key is never logged and never written to ``config.json``.
"""
from __future__ import annotations

import os
import re
import stat
import tempfile
from pathlib import Path

_NAME_RE = re.compile(r"^[A-Z_][A-Z0-9_]*$")
_MIN_LENGTH = 8
_MAX_LENGTH = 512


class SecretError(ValueError):
    """The name or value cannot be stored safely. The message never contains the value."""


def looks_like_key(text: str) -> bool:
    """True for pasted text that is clearly not an environment variable name."""
    text = text.strip()
    return len(text) >= 20 and _NAME_RE.fullmatch(text.upper()) is None


def clean_value(value: str) -> str:
    value = value.strip()
    if not _MIN_LENGTH <= len(value) <= _MAX_LENGTH:
        raise SecretError("The key has an unexpected length.")
    # The file is sourced by a shell, so keep to characters that need no escaping.
    if any(ch.isspace() or ord(ch) < 32 or ch in "'\"\\`$" for ch in value):
        raise SecretError("The key contains characters that cannot be stored.")
    return value


def write_secret(name: str, value: str, config_dir: Path) -> Path:
    """Set ``name`` in ``config_dir/secrets.env`` (mode 0600) and in this process."""
    name = name.strip().upper()
    if not _NAME_RE.fullmatch(name):
        raise SecretError("The variable name is invalid.")
    value = clean_value(value)
    config_dir = Path(config_dir)
    config_dir.mkdir(parents=True, exist_ok=True)
    path = config_dir / "secrets.env"
    if path.is_symlink():
        raise SecretError("secrets.env must not be a symbolic link.")
    lines: list[str] = []
    if path.exists():
        info = path.stat()
        if not stat.S_ISREG(info.st_mode) or info.st_uid != os.getuid():
            raise SecretError("secrets.env is not a regular file of this user.")
        lines = path.read_text(encoding="utf-8").splitlines()
    entry = f"{name}='{value}'"
    pattern = re.compile(rf"^\s*(export\s+)?{re.escape(name)}=")
    replaced = False
    for index, line in enumerate(lines):
        if pattern.match(line):
            lines[index] = entry
            replaced = True
    if not replaced:
        lines.append(entry)
    fd, tmp_name = tempfile.mkstemp(dir=config_dir, prefix=".secrets.", suffix=".tmp")
    try:
        os.fchmod(fd, 0o600)
        with os.fdopen(fd, "w", encoding="utf-8") as handle:
            handle.write("\n".join(lines) + "\n")
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(tmp_name, path)
    except BaseException:
        try:
            os.unlink(tmp_name)
        except OSError:
            pass
        raise
    os.environ[name] = value
    return path

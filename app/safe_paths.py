"""Validation of directories taken from environment variables."""

from __future__ import annotations

import os
import stat
from pathlib import Path


def trusted_env_dir(name: str) -> Path | None:
    """Return the directory named by environment variable ``name``, or ``None``.

    The value is only accepted when it is an absolute, normalised path without
    control characters or ``..`` components. A directory that already exists
    must belong to the current user and must not be writable by group or others.
    A path that does not exist yet is accepted (the caller creates it).
    """
    raw = os.environ.get(name, "")
    if not raw or not os.path.isabs(raw):
        return None
    if any(ord(char) < 32 or ord(char) == 127 for char in raw):
        return None
    if ".." in raw.split(os.sep):
        return None
    normalized = os.path.normpath(raw)
    try:
        info = os.stat(normalized)
    except FileNotFoundError:
        return Path(normalized)
    except OSError:
        return None
    if not stat.S_ISDIR(info.st_mode) or info.st_uid != os.getuid():
        return None
    if info.st_mode & (stat.S_IWGRP | stat.S_IWOTH):
        return None
    return Path(os.path.realpath(normalized))

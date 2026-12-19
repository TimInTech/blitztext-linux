"""Form conversions for the copy-only agent UI."""
from __future__ import annotations

import re

from app.agent_launch import LaunchProfile, parse_profile
from app.llm_service import sanitize_external_error


def environment(text: str) -> dict[str, str]:
    result = {}
    for line in text.split("\n"):
        if not line.strip():
            continue
        name, sep, value = line.partition("=")
        if not sep or name in result:
            raise ValueError("Expected one unique NAME=value per line")
        result[name] = value
    return result


def checked_profile(data: object) -> LaunchProfile:
    """Reject likely credentials before displaying or persisting an assignment."""
    profile = parse_profile(data)
    for name, value in profile.env.items():
        assignment = f"{name}={value}"
        if (re.search(r"(?:^|_)(?:KEY|TOKEN|PASSWORD|SECRET|PASSWD|CREDENTIALS?)$", name, re.I)
                or sanitize_external_error(assignment, len(assignment) + 32) != " ".join(assignment.split())
                or re.search(r"(?:gh[pousr]_|github_pat_|xox[baprs]-|AKIA|AIza)\S{12,}", value)):
            raise ValueError("Keep credentials out of profiles")
    return profile

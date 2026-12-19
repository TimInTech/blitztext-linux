"""Command snippets read from a Markdown file (Qt-free).

Format: optional ``## Group`` headings, one ``### Title`` per snippet, and the
first fenced code block below the title is the command. Snippets that look like
they contain a secret are never returned by :func:`load_snippets`; broken ones
(no closing fence, control characters) are dropped and counted.

See docs/snippets-and-settings-transfer.md.
"""
from __future__ import annotations

import logging
import os
import re
import unicodedata
from collections.abc import Iterable
from dataclasses import dataclass
from pathlib import Path

logger = logging.getLogger("blitztext.snippets")


@dataclass(frozen=True)
class Snippet:
    title: str
    command: str
    group: str = ""


class SnippetList(list):
    """``list[Snippet]`` that also reports how many snippets were withheld."""

    def __init__(self, items: Iterable[Snippet] = (), skipped_secrets: int = 0, skipped_invalid: int = 0) -> None:
        super().__init__(items)
        self.skipped_secrets = skipped_secrets
        self.skipped_invalid = skipped_invalid


_FENCE_RE = re.compile(r"^( {0,3})(`{3,}|~{3,})(.*)$")
_HEADING_RE = re.compile(r"^ {0,3}(#{1,6})(?:[ \t]+(.*))?$")


def _heading_text(raw: str) -> str:
    # Drop an optional closing sequence ("## Title ##"), keep "C#".
    return re.sub(r"(^|[ \t])#+$", "", raw.strip()).strip()


def _unsafe_text(value: str) -> bool:
    return any(c not in "\n\t" and unicodedata.category(c) in {"Cc", "Cf", "Zl", "Zp"} for c in value)


def parse_snippets(markdown: str) -> SnippetList:
    """Parse snippets; unterminated code blocks are dropped, not guessed."""
    snippets = SnippetList()
    next_title = None
    group = ""
    title = ""
    fence = ""  # opening marker while inside a code block
    indent = 0
    body: list[str] = []

    for line in markdown.lstrip("\ufeff").replace("\r\n", "\n").split("\n"):
        match = _FENCE_RE.match(line)
        if fence:
            # A new H3 followed by a fence usually means a missing closing
            # fence. Never copy the heading or the second command into the first.
            if next_title is not None and match and len(match.group(2)) >= len(fence):
                if title:
                    snippets.skipped_invalid += 1
                title, next_title = next_title, None
                indent, fence, body = len(match.group(1)), match.group(2), []
                continue
            heading = _HEADING_RE.match(line)
            if heading and heading.group(1) == "###":
                next_title = _heading_text(heading.group(2) or "")
            closes = (
                match is not None
                and match.group(2)[0] == fence[0]
                and len(match.group(2)) >= len(fence)
                and not match.group(3).strip()
            )
            if not closes:
                # Remove at most the indentation of the opening fence.
                leading = len(line) - len(line.lstrip(" "))
                body.append(line[min(indent, leading):])
                continue
            fence = ""
            if title and (_unsafe_text(title + group) or any(_unsafe_text(row) for row in body)):
                snippets.skipped_invalid += 1
                title = ""
                continue
            start = next((i for i, row in enumerate(body) if row.strip()), len(body))
            body = body[start:]
            while body and not body[-1].strip():
                body.pop()
            # A trailing newline is never part of the command: pasting must not execute it.
            if title and body:
                snippets.append(Snippet(title=title, command="\n".join(body), group=group))
            title = ""  # only the first block below a title counts
            continue

        # A backtick fence cannot have backticks in its info string (inline code).
        if match is not None and not (match.group(2)[0] == "`" and "`" in match.group(3)):
            indent = len(match.group(1))
            fence = match.group(2)
            next_title = None
            body = []
            continue

        heading = _HEADING_RE.match(line)
        if heading is None:
            continue
        level = len(heading.group(1))
        text = _heading_text(heading.group(2) or "")
        if level == 1:
            group, title = "", ""
        elif level == 2:
            group, title = text, ""
        elif level == 3:
            title = text

    if fence and title:
        snippets.skipped_invalid += 1
    return snippets


# --- secret detection -------------------------------------------------------

# Token shapes, including all of .github/secret-scan-patterns.txt (assignments
# such as OPENAI_API_KEY are covered by _ASSIGNMENT_RE below).
_KNOWN_KEY_RE = re.compile(
    r"(?<![A-Za-z0-9])sk-[A-Za-z0-9_-]{20,}"
    r"|(?:AKIA|ASIA)[0-9A-Z]{16}"
    r"|gh[pousr]_[A-Za-z0-9]{36}"
    r"|github_pat_[A-Za-z0-9_]{20,}"
    r"|glpat-[A-Za-z0-9_-]{20,}"
    r"|(?<![A-Za-z0-9])hf_[A-Za-z0-9]{30,}"
    r"|xox[abprs]-[A-Za-z0-9-]{10,}"
    r"|hooks\.slack\.com/services/"
    r"|discord(?:app)?\.com/api/webhooks/"
    r"|AIza[0-9A-Za-z_-]{35}"
    r"|-----BEGIN [A-Z ]*PRIVATE KEY-----"
    r"|eyJ[A-Za-z0-9_-]{8,}\.eyJ[A-Za-z0-9_-]{8,}\.[A-Za-z0-9_-]{8,}"
)
_AUTH_HEADER_RE = re.compile(
    r"(?i)(?:\bbearer|\bauthorization:[ \t]*(?:token|basic|apikey))[ \t]+[A-Za-z0-9._~+/=-]{16,}"
)
_URL_PASSWORD_RE = re.compile(r"(?i)\b[a-z][a-z0-9+.-]{0,31}://[^\s/:@'\"]*:([^\s/@'\"]+)@")
_VALUE = r"(\"[^\"\n]*\"|'[^'\n]*'|[^\s\"';&|]*)"
# NAME=value and "name": "value" where the name ends like a credential.
_ASSIGNMENT_RE = re.compile(
    r"(?i)(?:password|passwd|passphrase|_pass|_pwd|token|secret|(?:(?<![a-z])|api|access|private)key)s?(?:_[a-z0-9_]{1,64})?"
    r"(?:[\"']?[ \t]*:[ \t]*(?=[\"'])|[ \t]*=[ \t]*)" + _VALUE
)
_HEADER_RE = re.compile(r"(?i)\b(?:x-)?api[-_]key:[ \t]*" + _VALUE)
_USER_RE = re.compile(r"""(?:^|\s)(?:-u[ \t]*|--user[= \t]+)["']?[^:\s"']+:([^\s"']+)""")
_FLAG_RE = re.compile(
    r"(?i)(?:--(?:password|passwd|token|secret|api[-_]?key|client[-_]secret|access[-_]token)"
    r"(?:=|[ \t]+)|\bsshpass[ \t]+-p[ \t]*)" + _VALUE
)
# Values that are references, paths or placeholders rather than the secret itself.
_HARMLESS_VALUE_RE = re.compile(
    r"(?i)^(?:[$<`=\-{%].*"
    r"|(?:~|\.|\.\.)/.*"
    r"|/[\w.-]+/[\w./-]*"
    r"|[\w.-]+\.(?:pem|key|pub|crt|json|env|txt|ya?ml)"
    r"|id=.*"
    r"|x{3,}|\*+|\.{3}.*|…|changeme|example|true|false|none|null"
    r"|(?:your|dein)[_-].*|platzhalter)$"
)
_HEX_RE = re.compile(r"(?<![A-Za-z0-9])(?<!sha256:)(?<!sha512:)[0-9a-fA-F]{32,}(?![A-Za-z0-9])")
_PADDED_BASE64_RE = re.compile(r"(?<![A-Za-z0-9+/])[A-Za-z0-9+/]{40,}={1,2}")
_TOKEN_RUN_RE = re.compile(r"[A-Za-z0-9+_-]{32,}")


def _is_literal(value: str) -> bool:
    if value.startswith("'$"):
        return True  # single quotes prevent shell expansion
    value = value.strip().strip("\"'").strip()
    return bool(value) and _HARMLESS_VALUE_RE.match(value) is None


def contains_known_key(text: str) -> bool:
    """Strict check: recognisable key shapes, auth headers and URL passwords."""
    if _KNOWN_KEY_RE.search(text) or _AUTH_HEADER_RE.search(text):
        return True
    return bool(_URL_PASSWORD_RE.search(text))


def _has_random_chain(text: str) -> bool:
    if _HEX_RE.search(text) or _PADDED_BASE64_RE.search(text):
        return True
    for run in _TOKEN_RUN_RE.findall(text):
        # Ordinary long names consist of short words; random tokens have long mixed pieces.
        for piece in re.split(r"[-_]", run):
            if (
                len(piece) >= 16
                and any(c.islower() for c in piece)
                and any(c.isupper() for c in piece)
                and any(c.isdigit() for c in piece)
            ):
                return True
    return False


def looks_secret(command: str) -> bool:
    """Heuristic filter for the menu; errs on the side of hiding."""
    if contains_known_key(command):
        return True
    for pattern in (_ASSIGNMENT_RE, _FLAG_RE, _HEADER_RE, _USER_RE):
        if any(_is_literal(m.group(1)) for m in pattern.finditer(command)):
            return True
    return _has_random_chain(command)


# --- files ------------------------------------------------------------------


MAX_BYTES = 1024 * 1024


def load_snippets(path: Path) -> SnippetList:
    """Return displayable snippets; a missing or unreadable file gives ``[]``.

    The result is a :class:`SnippetList`; ``skipped_secrets`` counts the
    snippets withheld because command, title or group looked like a secret.
    """
    path = Path(path)
    try:
        if not path.is_file():
            return SnippetList()
        with path.open("rb") as stream:
            raw = stream.read(MAX_BYTES + 1)
        if len(raw) > MAX_BYTES:
            logger.warning("Snippet file is larger than %d bytes and was ignored", MAX_BYTES)
            return SnippetList()
        parsed = parse_snippets(raw.decode("utf-8-sig"))
    except (OSError, UnicodeDecodeError):
        logger.warning("Snippet file could not be read", exc_info=True)
        return SnippetList()

    visible = [
        s for s in parsed
        if not (looks_secret(s.command) or looks_secret(s.title) or looks_secret(s.group))
    ]
    skipped = len(parsed) - len(visible)
    if skipped:
        # Only the number: neither title nor command belongs in the log.
        logger.warning("Withheld %d snippet(s) that look like they contain a secret", skipped)
    return SnippetList(visible, skipped, parsed.skipped_invalid)


def default_local_path() -> Path:
    return Path.home() / ".config" / "blitztext-linux" / "snippets.md"


_EXAMPLE = """\
# Blitztext-Befehle

`## Gruppe` ist optional, jeder `### Titel` braucht darunter einen Codeblock.
Keine Passwörter oder Schlüssel eintragen.

## Blitztext

### Dienst neu starten

```bash
systemctl --user restart blitztext-linux
```

### Protokoll verfolgen

```bash
journalctl --user -u blitztext-linux -f
```

## Git

### Letzte Commits

```bash
git log --oneline -n 10
```
"""


def ensure_local_default(path: Path) -> Path:
    """Create the example file (0600) if missing; never overwrite or re-chmod."""
    path = Path(path)
    folder = path.parent
    if not folder.is_dir():
        folder.mkdir(mode=0o700, parents=True, exist_ok=True)
        os.chmod(folder, 0o700)  # independent of the umask
    try:
        fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    except FileExistsError:
        return path
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as handle:
            os.fchmod(handle.fileno(), 0o600)
            handle.write(_EXAMPLE)
    except BaseException:
        path.unlink(missing_ok=True)  # a partial file would never be completed later
        raise
    return path

#!/usr/bin/env python3
"""Decide whether main holds an unpublished version, and write its release notes.

Usage: python scripts/release_plan.py --latest v0.9.3 --notes notes.md
Prints ``release=true|false`` and ``tag=vX.Y.Z`` for GITHUB_OUTPUT. A new version
without a changelog section is an error, so nothing is published undocumented.
"""
from __future__ import annotations

import argparse
import ast
from pathlib import Path


def _parse(value: str) -> tuple[int, ...]:
    parts = value.removeprefix('v').split('.')
    if len(value) > 64 or len(parts) != 3 or not all(
            part.isascii() and part.isdecimal() and (part == '0' or not part.startswith('0'))
            for part in parts):
        raise ValueError(f'Not a stable numeric version: {value!r}')
    return tuple(int(part) for part in parts)


def app_version(source: Path) -> str:
    tree = ast.parse((source / 'app/__init__.py').read_text(encoding='utf-8'))
    for node in tree.body:
        if isinstance(node, ast.Assign) and any(
                isinstance(t, ast.Name) and t.id == '__version__' for t in node.targets):
            return ast.literal_eval(node.value)
    raise ValueError('app/__init__.py has no __version__.')


def changelog_section(text: str, version: str) -> str:
    lines = text.splitlines()
    start = next((i for i, line in enumerate(lines) if line.startswith(f'## [{version}]')), None)
    if start is not None:
        end = next((i for i in range(start + 1, len(lines)) if lines[i].startswith('## [')), len(lines))
        section = '\n'.join(lines[start + 1:end]).strip()
        if section:
            return section + '\n'
    raise ValueError(f'CHANGELOG.md has no entries for {version}.')


def plan(source: Path, latest: str) -> tuple[bool, str, str]:
    """Return (release needed, tag, notes)."""
    version = app_version(source)
    if _parse(version) <= _parse(latest):
        return False, f'v{version}', ''
    notes = changelog_section((source / 'CHANGELOG.md').read_text(encoding='utf-8'), version)
    return True, f'v{version}', notes


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--latest', required=True, help='tag of the latest published release')
    parser.add_argument('--notes', type=Path, required=True)
    parser.add_argument('--source', type=Path, default=Path(__file__).resolve().parents[1])
    args = parser.parse_args()
    try:
        needed, tag, notes = plan(args.source, args.latest)
    except (ValueError, OSError) as exc:
        parser.error(str(exc))
    if needed:
        args.notes.write_text(notes, encoding='utf-8')
    print(f'release={str(needed).lower()}')
    print(f'tag={tag}')


if __name__ == '__main__':
    main()

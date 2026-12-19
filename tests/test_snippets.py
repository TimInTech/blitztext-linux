"""Tests for the Markdown command snippets (Qt-free).

Fake secrets are assembled from parts so that the repository's secret scan does
not flag this file.
"""
import os
import stat

import pytest

from app.snippets import (
    Snippet,
    default_local_path,
    ensure_local_default,
    load_snippets,
    looks_secret,
    parse_snippets,
)

PW = "hunter" + "22"  # assembled at runtime: fake password for the secret filter


def test_groups_and_multiline_commands():
    markdown = (
        "# Doc\n\n## Git\n\n### Log\nText.\n\n```bash\ngit log --oneline\n```\n\n"
        "## Docker\n### Up\n```\ndocker compose pull\n\ndocker compose up -d\n```\n"
    )
    assert parse_snippets(markdown) == [
        Snippet("Log", "git log --oneline", "Git"),
        Snippet("Up", "docker compose pull\n\ndocker compose up -d", "Docker"),
    ]


def test_without_groups_crlf_and_bom():
    markdown = "\ufeff### A\r\n~~~\r\nls -la\r\n~~~\r\n"
    assert parse_snippets(markdown) == [Snippet("A", "ls -la")]


def test_only_first_block_below_title_counts():
    markdown = "### A\n```\nfirst\n```\n```\nsecond\n```\n```\nthird\n```\n"
    assert parse_snippets(markdown) == [Snippet("A", "first")]


def test_headings_inside_code_are_part_of_the_command():
    markdown = "### A\n````\n## not a group\n```\n````\n"
    assert parse_snippets(markdown) == [Snippet("A", "## not a group\n```")]


def test_indented_fence_is_dedented():
    markdown = "### A\n  ```\n  for x in *; do\n    echo $x\n  done\n  ```\n"
    assert parse_snippets(markdown)[0].command == "for x in *; do\n  echo $x\ndone"


@pytest.mark.parametrize("markdown", [
    "",
    "just text",
    "```\nno title\n```\n",
    "### Title without block\n",
    "### A\n```\nunterminated",
    "### A\n```\n\n```\n",
    "###\n```\nls\n```\n",
    "### A\n## New group\n```\nls\n```\n",
])
def test_broken_markdown_gives_nothing(markdown):
    assert parse_snippets(markdown) == []


@pytest.mark.parametrize("command", [
    "echo sk-" + "a1B2" * 8,
    "gh auth login --with-token <<< ghp_" + "a" * 36,
    "echo github_pat_" + "A1_" * 10,
    "aws configure set id AKIA" + "ABCDEFGH" * 2,
    "echo ASIA" + "ABCDEFGH" * 2,
    "echo xoxb-" + "1234567890-abc",
    "curl https://hooks.slack" + ".com/services/T0/B0/x",
    "curl https://discord" + ".com/api/webhooks/1/x",
    "echo AIza" + "a1B_" * 9,
    "echo '-----BEGIN OPENSSH " + "PRIVATE KEY-----'",
    "export OPENAI_API_KEY" + "=abcdef123456",
    "APP_SECRET" + " = " + PW,
    "GITHUB_TOKEN" + "='abc123def' gh pr list",
    "PGPASSWORD" + "=" + PW[:-1] + " psql -h db",
    "curl 'https://api.example.com/?api_key" + "=abc123'",
    "curl -d '{\"pass" + "word\": \"" + PW + "\"}' localhost",
    "docker login --pass" + "word " + PW,
    "sshpass -p " + PW + " ssh host",
    "curl -H 'Authorization: Bearer " + "abcd1234" * 3 + "' x",
    "git clone https://user:" + PW + "@example.com/r.git",
    "echo " + "0123456789abcdef" * 2,
    "echo " + "QWxhZGRpbjpvcGVu" * 3 + "==",
    "echo " + "aB3dE5gH7jK9mN1p" * 3,
])
def test_secrets_are_detected(command):
    assert looks_secret(command)


@pytest.mark.parametrize("command", [
    "git log --oneline",
    "git log --oneline --graph --decorate --all",
    "systemctl --user restart blitztext-linux",
    "journalctl --user -u blitztext-linux -f",
    "ssh-keygen -t ed25519 -f ~/.ssh/id_ed25519",
    "ssh -o StrictHostKeyChecking=no host",
    "export GITHUB_TOKEN=$(gh auth token)",
    "export OPENAI_API_KEY" + "=\"$MY_VARIABLE\"",
    "TOKEN=<token> ./deploy.sh",
    "docker login -u me --password-stdin",
    "tool --key=./certs/server.pem",
    "find /usr/local/share/applications -name '*.desktop'",
    "docker pull alpine@sha256:" + "0123456789abcdef" * 4,
    "./task" + "-manager-with-a-rather-long-descriptive-name --all",
    "git checkout feature/snippets-settings-transfer",
    "rsync -a ~/Projekte2024/BlitztextLinux/ backup:/srv/backup/",
])
def test_harmless_commands_pass(command):
    assert not looks_secret(command)


def test_load_skips_and_counts_secrets(tmp_path):
    path = tmp_path / "s.md"
    path.write_text(
        "### ok\n```\nls\n```\n### bad\n```\necho ghp_" + "a" * 36 + "\n```\n",
        encoding="utf-8",
    )
    loaded = load_snippets(path)
    assert loaded == [Snippet("ok", "ls")]
    assert loaded.skipped_secrets == 1


def test_load_missing_or_unreadable(tmp_path):
    assert load_snippets(tmp_path / "missing.md") == []
    assert load_snippets(tmp_path) == []
    binary = tmp_path / "bin.md"
    binary.write_bytes(b"\xff\xfe\x00\x81")
    assert load_snippets(binary) == []


def test_default_path(monkeypatch, tmp_path):
    monkeypatch.setenv("HOME", str(tmp_path))
    assert default_local_path() == tmp_path / ".config" / "blitztext-linux" / "snippets.md"


def test_ensure_local_default_creates_private_example(tmp_path):
    path = tmp_path / "conf" / "snippets.md"
    old = os.umask(0o022)
    try:
        assert ensure_local_default(path) == path
    finally:
        os.umask(old)
    assert stat.S_IMODE(path.stat().st_mode) == 0o600
    assert stat.S_IMODE(path.parent.stat().st_mode) == 0o700
    loaded = load_snippets(path)
    assert len(loaded) == 2
    assert not any(item.group == "Git" for item in loaded)
    assert loaded.skipped_secrets == 0


def test_ensure_local_default_never_overwrites(tmp_path):
    path = tmp_path / "snippets.md"
    path.write_text("mine", encoding="utf-8")
    path.chmod(0o640)
    folder_mode = stat.S_IMODE(tmp_path.stat().st_mode)
    ensure_local_default(path)
    assert path.read_text(encoding="utf-8") == "mine"
    assert stat.S_IMODE(path.stat().st_mode) == 0o640
    assert stat.S_IMODE(tmp_path.stat().st_mode) == folder_mode


@pytest.mark.parametrize("command", [
    "DB_PASS" + "=" + PW, "curl -u admin" + ":" + PW, "curl -H 'X-API" + "-Key: " + "a1b2c3" * 2 + "'",
    "PASS" + "WORD='$ommer" + "2026'", "API_KEY" + "_PROD=abcdef12",
])
def test_additional_credentials_are_withheld(command):
    assert looks_secret(command)


def test_damaged_commands_counted_separately_and_never_merged(tmp_path):
    path = tmp_path / "commands.md"
    path.write_bytes(
        b"### Broken\n```bash\nrm example\n### Next\n```bash\nls\n```\n"
        b"### Return\n```\nls\rid\n```\n### Escape\n```\nls\x1b[31m\n```\n"
        b"### Secret\n```\nDB_PASS=" + PW.encode() + b"\n```\n### Unclosed\n```\nls"
    )
    items = load_snippets(path)
    assert items == [Snippet("Next", "ls")]
    assert items.skipped_invalid == 4 and items.skipped_secrets == 1


def test_oversized_snippet_file_is_ignored(tmp_path):
    from app.snippets import MAX_BYTES, load_snippets

    path = tmp_path / "big.md"
    path.write_text("### A\n```\nls\n```\n" + " " * MAX_BYTES)
    assert len(load_snippets(path)) == 0
    path.write_text("### A\n```\nls\n```\n")
    assert len(load_snippets(path)) == 1


def test_default_local_path_follows_xdg_config_home(monkeypatch, tmp_path):
    from app.snippets import default_local_path

    monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp_path))
    assert default_local_path() == tmp_path / "blitztext-linux" / "snippets.md"
    monkeypatch.delenv("XDG_CONFIG_HOME")
    assert default_local_path().parts[-3:] == (".config", "blitztext-linux", "snippets.md")

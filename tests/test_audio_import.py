import os
import subprocess
from pathlib import Path
from unittest.mock import patch

import pytest

from app import audio_import as ai


def test_order(tmp_path):
    paths = []
    for i, name in enumerate(("b.wav", "a.wav", "a.wav")):
        path = tmp_path / str(i) / name
        path.parent.mkdir()
        path.touch()
        os.utime(path, (10-i, 10-i))
        paths.append(path)
    assert ai.sort_inputs(paths) == paths[::-1]
    assert ai.merge_transcripts([" one ", "", "two"]) == "one\n\ntwo"


def test_batch(tmp_path, monkeypatch):
    monkeypatch.setattr(ai, "runtime_dir", lambda: str(tmp_path))
    paths = [tmp_path / name for name in ("a.ogg", "b.opus", "c.m4a", "d.mp3", "e.wav")]
    for path in paths:
        path.write_bytes(path.name.encode())
    outputs = []

    def convert(cmd, **kwargs):
        assert cmd[0] == "ffmpeg" and kwargs["check"]
        output = Path(cmd[-1])
        outputs.append(output)
        assert output.parent.stat().st_mode & 0o777 == 0o700
        assert output.stat().st_mode & 0o777 == 0o600
        data = Path(cmd[cmd.index("-i") + 1]).read_bytes()
        if data == b"b.opus":
            raise subprocess.CalledProcessError(1, cmd)
        output.write_bytes(data)

    with patch.object(ai.subprocess, "run", side_effect=convert):
        text, errors = ai.import_audio(paths[::-1], Path.read_text)
    assert text == "a.ogg\n\nc.m4a\n\nd.mp3\n\ne.wav"
    assert [p for p, _ in errors] == [paths[1]]
    assert len(outputs) == 5 and all(not p.parent.exists() for p in outputs)


def test_limits(tmp_path, monkeypatch):
    path = tmp_path / "ok.wav"
    path.write_bytes(b"xx")
    link = tmp_path / "link.wav"
    link.symlink_to(path)
    bad = tmp_path / "bad.txt"
    bad.touch()
    folder = tmp_path / "folder.wav"
    folder.mkdir()
    for inputs in ([bad], [folder], [link], [path] * (ai.MAX_FILES + 1)):
        with pytest.raises(ValueError):
            ai.sort_inputs(inputs)
    monkeypatch.setattr(ai, "MAX_BYTES", 1)
    with pytest.raises(ValueError):
        ai.sort_inputs([path])


def test_natural_order_and_symlinked_parent(tmp_path):
    real = tmp_path / "real"
    real.mkdir()
    (tmp_path / "link").symlink_to(real)
    paths = []
    for name in ("Audio 10.ogg", "Audio 2.ogg", "Audio 1.ogg"):
        (real / name).write_bytes(b"x")
        paths.append(tmp_path / "link" / name)
    ordered = ai.sort_inputs(paths)
    assert [p.name for p in ordered] == ["Audio 1.ogg", "Audio 2.ogg", "Audio 10.ogg"]


def _sorted_names(tmp_path, names):
    """Sort empty files that all share one modification time, as after copying."""
    paths = []
    for name in reversed(names):
        path = tmp_path / name
        path.touch()
        os.utime(path, (1000, 1000))
        paths.append(path)
    return [path.name for path in ai.sort_inputs(paths)]


@pytest.mark.parametrize("expected", [
    # Android: ten messages of one chat, counter order across PTT and AUD.
    [f"{'AUD' if n % 3 == 0 else 'PTT'}-20261219-WA{n:04d}.opus" for n in range(1, 11)],
    # Android: the date wins over the counter.
    ["PTT-20261231-WA0009.opus", "PTT-20270101-WA0001.opus"],
    # iOS export: timestamp across midnight, then the chat sequence number.
    ["00000015-AUDIO-2026-12-19-23-59-58.opus", "00000016-AUDIO-2026-12-20-00-00-03.opus",
     "00000017-AUDIO-2026-12-20-00-00-03.opus"],
    # Web/desktop download, 24 hour clock, mixed prefixes and extensions.
    ["WhatsApp Audio 2026-12-19 at 9.05.00.ogg", "WhatsApp Ptt 2026-12-19 at 13.20.14.opus",
     "WhatsApp Audio 2026-12-19 at 23.59.59.m4a", "WhatsApp Audio 2026-12-20 at 00.00.01.mp3"],
    # 12 hour clock: 12 AM is midnight, 12 PM is noon.
    ["WhatsApp Ptt 2026-12-19 at 12.10.00 AM.ogg", "WhatsApp Ptt 2026-12-19 at 5.32.47 AM.ogg",
     "WhatsApp Ptt 2026-12-19 at 12.00.00 PM.ogg", "WhatsApp Ptt 2026-12-19 at 1.00.00 PM.ogg"],
    # Copies follow their original in numeric order.
    ["PTT-20261219-WA0001.opus", "PTT-20261219-WA0001 (1).opus",
     "PTT-20261219-WA0001 (2).opus", "PTT-20261219-WA0001 (10).opus",
     "PTT-20261219-WA0002.opus"],
    # Recognised names come first, unknown names keep natural order.
    ["PTT-20261219-WA0001.opus", "Audio.ogg", "Audio (1).ogg", "Audio 2.mp3",
     "Audio 10.wav", "memo.m4a"],
])
def test_whatsapp_order(tmp_path, expected):
    assert _sorted_names(tmp_path, expected) == expected


def test_dialog_filter():
    assert ai.dialog_filter() == "Audio (*.m4a *.mp3 *.ogg *.opus *.wav)"
    assert ai.dialog_filter("Sprachnachrichten").startswith("Sprachnachrichten (*.")

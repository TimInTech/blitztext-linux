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
    """The first name gets the newest modification time, so the name has to win."""
    paths = []
    for age, name in enumerate(names):
        path = tmp_path / name
        path.touch()
        os.utime(path, (1000 - age, 1000 - age))
        paths.append(path)
    return [path.name for path in ai.sort_inputs(reversed(paths))]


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
    # Mixed origins across midnight: without a time of day, Android comes first.
    ["PTT-20261219-WA0007.opus", "WhatsApp Ptt 2026-12-19 at 8.00.00.ogg",
     "00000015-AUDIO-2026-12-19-23-59-58.opus", "AUDIO-2026-12-20-00-00-03.m4a",
     "PTT-20261221-WA0001.opus"],
    # A trailing hash does not move a download out of the chronology.
    ["WhatsApp Ptt 2026-12-19 at 08.00.00_1a2b3c4d.ogg",
     "WhatsApp Ptt 2026-12-19 at 09.00.00.ogg"],
    # Copy markers other than " (1)" stay next to their original.
    ["PTT-20261219-WA0001.opus", "PTT-20261219-WA0001 (Kopie).opus",
     "PTT-20261219-WA0002.opus"],
    ["AUDIO-2026-12-19-08-00-00.m4a", "AUDIO-2026-12-19-08-00-00 2.m4a",
     "AUDIO-2026-12-19-09-00-00.m4a"],
    # Translated words between date and time.
    ["WhatsApp Audio 2026-12-19 um 08.00.00.ogg", "WhatsApp Ptt 2026-12-19 à 09.00.00.ogg",
     "WhatsApp Audio 2026-12-19 a las 10.00.00.ogg", "WhatsApp Ptt 2026-12-19 at 11.00.00.ogg"],
    # iOS, repeated hour of a clock change: the time wins over the sequence number.
    ["00000041-AUDIO-2026-10-25-02-03-00.opus", "00000040-AUDIO-2026-10-25-02-58-00.opus"],
    # Impossible dates and times are treated as unknown names.
    ["PTT-20261219-WA0001.opus", "PTT-20260231-WA0001.opus"],
    ["WhatsApp Ptt 2026-12-19 at 9.00.00.ogg", "WhatsApp Ptt 2026-12-19 at 13.00.00 PM.ogg",
     "WhatsApp Ptt 2026-12-19 at 25.00.00.ogg"],
])
def test_whatsapp_order(tmp_path, expected):
    assert _sorted_names(tmp_path, expected) == expected


def test_error_contract(tmp_path):
    bad = tmp_path / "bad.txt"
    bad.touch()
    with pytest.raises(ValueError) as exc:
        ai.sort_inputs([bad])
    assert [path for path, _ in exc.value.args[0]] == [bad]


def test_digit_like_characters_do_not_break_sorting(tmp_path):
    names = ["Raum 10².ogg", "①.ogg"]
    assert sorted(_sorted_names(tmp_path, names)) == sorted(names)


def test_dialog_filter():
    assert ai.dialog_filter() == "Audio (*.m4a *.mp3 *.ogg *.opus *.wav)"
    assert ai.dialog_filter("Sprachnachrichten").startswith("Sprachnachrichten (*.")

"""Raw-transcript rescue on rewrite failure and the paste focus guard."""
from unittest.mock import MagicMock, patch

from app.blitztext_linux import _TranscribeWorker
from app.workflows import WorkflowType


def _worker(tmp_path, workflow, autopaste, focus_before=None, llm=None):
    wav = tmp_path / "a.wav"
    wav.write_bytes(b"RIFF")
    paste = MagicMock()
    worker = _TranscribeWorker(
        wav_file=wav, model="base", language="de", backend="openai-whisper",
        workflow=workflow, llm_service=llm or MagicMock(), autopaste=autopaste,
        paste_service=paste, focus_before=focus_before,
    )
    worker.signals = MagicMock()
    return worker, paste


def test_rewrite_failure_keeps_raw_transcript_on_clipboard(tmp_path):
    llm = MagicMock()
    llm.rewrite.side_effect = RuntimeError("timeout")
    worker, paste = _worker(tmp_path, WorkflowType.TEXT_IMPROVER, True, llm=llm)
    with patch("app.blitztext_linux.transcribe", return_value="hallo welt"):
        worker.run()
    paste.clipboard_only.assert_called_once_with("hallo welt")
    paste.paste.assert_not_called()
    message = worker.signals.error.emit.call_args.args[0]
    assert "timeout" in message and "Zwischenablage" in message
    worker.signals.result.emit.assert_not_called()


def test_changed_focus_copies_instead_of_pasting(tmp_path):
    worker, paste = _worker(tmp_path, WorkflowType.TRANSCRIPTION, True, focus_before="1")
    with patch("app.blitztext_linux.transcribe", return_value="hallo"), \
            patch("app.blitztext_linux.focus_service.active_window_id", return_value="2"), \
            patch("app.blitztext_linux.notify_service.notify") as notify:
        worker.run()
    paste.clipboard_only.assert_called_once_with("hallo")
    paste.paste.assert_not_called()
    notify.assert_called_once()


def test_same_or_unknown_focus_pastes_as_before(tmp_path):
    for before, now in (("1", "1"), (None, None), ("1", None)):
        worker, paste = _worker(tmp_path, WorkflowType.TRANSCRIPTION, True, focus_before=before)
        with patch("app.blitztext_linux.transcribe", return_value="hallo"), \
                patch("app.blitztext_linux.focus_service.active_window_id", return_value=now):
            worker.run()
        paste.paste.assert_called_once_with("hallo")
        paste.clipboard_only.assert_not_called()

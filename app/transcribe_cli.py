"""One-shot local transcription without starting the tray or hotkey workers."""
import sys
from contextlib import redirect_stdout
from pathlib import Path

from app import audio_import
from app.config import Config
from app.i18n import t
from app.transcribe import transcribe


def _read(text: str, config: Config) -> int:
    from PyQt6.QtWidgets import QApplication

    from app import theme
    from app.tts_window import TtsWindow

    app = QApplication([sys.argv[0]])
    theme.apply_theme(app)
    window = TtsWindow(config)
    window.set_text(text)
    window.show()
    return app.exec()


def run(paths: list[Path], config: Config, read: bool) -> int:
    if len(paths) > audio_import.MAX_FILES:
        print(t("cli.limit").format(limit=audio_import.MAX_FILES), file=sys.stderr)
        return 1
    parts = []
    failed = False
    backend = "openai-whisper" if config.backend == "openai-whisper" else "faster-whisper"
    for path in paths:
        try:
            # Keep engine output out of the transcript stream.
            with redirect_stdout(sys.stderr), audio_import.to_wav(path) as wav:
                part = transcribe(wav, backend=backend, model=config.model,
                                  language=config.language, custom_terms=config.custom_terms)
            if not part.strip():
                raise ValueError
            parts.append(part)
        except Exception:
            print(t("cli.error").format(file=path), file=sys.stderr)
            failed = True
    text = audio_import.merge_transcripts(parts)
    if text:
        print(text, flush=True)
        if read and _read(text, config):
            return 1
    return int(failed or not text)

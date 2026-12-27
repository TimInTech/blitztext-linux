"""One-click setup of local Piper read-aloud: the ``piper-tts`` package and one voice.

Nothing here runs unless the user confirms the download in the read-aloud window.
Voices come from the public ``rhasspy/piper-voices`` repository on Hugging Face.
Downloads go to ``*.part`` files and are renamed only after the size matches, so a
cancelled or interrupted download never leaves a half voice behind.
"""
from __future__ import annotations

import os
import subprocess
import urllib.request
from dataclasses import dataclass
from pathlib import Path
from typing import Callable, Optional

VOICE_BASE_URL = "https://huggingface.co/rhasspy/piper-voices/resolve/main"
PIP_PACKAGE = "piper-tts"
CHUNK = 256 * 1024

ProgressFn = Callable[[str, int, int], None]  # step, done bytes, total bytes (0 = unknown)
CancelFn = Callable[[], bool]


class InstallCancelled(Exception):
    """The user cancelled; partial files were removed."""


class InstallError(Exception):
    """A step failed. The message is safe to show to the user."""


@dataclass(frozen=True)
class PiperVoice:
    key: str
    label: str
    path: str  # below VOICE_BASE_URL, without extension
    approx_mb: int

    @property
    def filename(self) -> str:
        return self.key

    def urls(self) -> list[tuple[str, str]]:
        base = f"{VOICE_BASE_URL}/{self.path}/{self.key}"
        return [(f"{base}.onnx", f"{self.key}.onnx"), (f"{base}.onnx.json", f"{self.key}.onnx.json")]


DEFAULT_VOICE = PiperVoice(
    key="de_DE-thorsten-medium",
    label="Thorsten (Deutsch, medium)",
    path="de/de_DE/thorsten/medium",
    approx_mb=64,
)


def piper_installed(venv_python: str) -> bool:
    return Path(venv_python).parent.joinpath("piper").is_file()


def voice_installed(voices_dir: Path, voice: PiperVoice = DEFAULT_VOICE) -> bool:
    return all((voices_dir / name).is_file() for _url, name in voice.urls())


def install_piper_package(venv_python: str, cancelled: CancelFn, on_progress: Optional[ProgressFn] = None) -> None:
    """``pip install piper-tts`` into the app's own virtualenv (cancellable)."""
    if not Path(venv_python).is_file():
        raise InstallError("The app's Python environment (.venv) was not found.")
    if on_progress:
        on_progress("pip", 0, 0)
    proc = subprocess.Popen(
        [venv_python, "-m", "pip", "install", "--quiet", "--disable-pip-version-check", PIP_PACKAGE],
        stdout=subprocess.DEVNULL,
        stderr=subprocess.PIPE,
        text=True,
    )
    while True:
        try:
            _out, err = proc.communicate(timeout=0.3)
            break
        except subprocess.TimeoutExpired:
            if cancelled():
                proc.terminate()
                try:
                    proc.wait(timeout=5)
                except subprocess.TimeoutExpired:
                    proc.kill()
                raise InstallCancelled()
    if proc.returncode != 0:
        tail = (err or "").strip().splitlines()[-1:] or ["pip failed"]
        raise InstallError(tail[0][:300])


def download_voice(
    voice: PiperVoice,
    voices_dir: Path,
    cancelled: CancelFn,
    on_progress: Optional[ProgressFn] = None,
    opener: Callable[..., object] = urllib.request.urlopen,
) -> Path:
    """Download one voice (.onnx + .onnx.json). Returns the .onnx path."""
    voices_dir.mkdir(parents=True, exist_ok=True)
    for url, name in voice.urls():
        target = voices_dir / name
        if target.is_file():
            continue
        part = voices_dir / (name + ".part")
        try:
            with opener(url, timeout=30) as response:  # type: ignore[call-arg]
                total = int(response.headers.get("Content-Length") or 0)
                done = 0
                with open(part, "wb") as handle:
                    while True:
                        if cancelled():
                            raise InstallCancelled()
                        chunk = response.read(CHUNK)
                        if not chunk:
                            break
                        handle.write(chunk)
                        done += len(chunk)
                        if on_progress:
                            on_progress(name, done, total)
            if total and done != total:
                raise InstallError(f"Incomplete download of {name}.")
            if done == 0:
                raise InstallError(f"Empty download of {name}.")
            os.replace(part, target)
        except InstallCancelled:
            _unlink(part)
            raise
        except InstallError:
            _unlink(part)
            raise
        except Exception as exc:
            _unlink(part)
            raise InstallError(f"Download failed: {exc}") from exc
    return voices_dir / f"{voice.key}.onnx"


def install_all(
    venv_python: str,
    voices_dir: Path,
    cancelled: CancelFn,
    on_progress: Optional[ProgressFn] = None,
    voice: PiperVoice = DEFAULT_VOICE,
    opener: Callable[..., object] = urllib.request.urlopen,
) -> None:
    """Install what is missing: the package first, then the voice."""
    if not piper_installed(venv_python):
        install_piper_package(venv_python, cancelled, on_progress)
    if not voice_installed(voices_dir, voice):
        download_voice(voice, voices_dir, cancelled, on_progress, opener)


def _unlink(path: Path) -> None:
    try:
        path.unlink()
    except OSError:
        pass


def default_venv_python() -> str:
    return str(Path(__file__).resolve().parents[1] / ".venv" / "bin" / "python")


__all__ = [
    "DEFAULT_VOICE", "InstallCancelled", "InstallError", "PiperVoice", "default_venv_python",
    "download_voice", "install_all", "install_piper_package", "piper_installed", "voice_installed",
]

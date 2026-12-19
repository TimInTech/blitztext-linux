# Local Transcription Backends

BlitztextLinux does **not** use WhisperKit/CoreML model bundles.
On Linux, transcription runs through the Whisper Python backends configured in the app:

- `openai-whisper` (default)
- `faster-whisper` (optional)
- `openrouter` and `openai-cloud` (optional cloud transcription; the audio leaves your machine, see [privacy notes](privacy.md))

Supported model names in the Linux app are:
`tiny`, `base`, `small`, `medium`, `large`, `large-v2`, `large-v3`, `large-v3-turbo`.

## Linux install path

The recommended installer sets up the backend environment automatically:

```bash
bash scripts/install.sh
```

Under the hood, the installer prepares a Python 3.11-compatible virtual environment, installs `openai-whisper`, and can inject `faster-whisper`.

## Model cache

With `faster-whisper` a model is loaded from the local Hugging Face cache (`~/.cache/huggingface/hub`) first, without any network request. Only if it is not cached is it downloaded once, and the log says so. Once a model is cached, local dictation works without an internet connection.

The loaded Whisper model stays in memory between dictations, so only the first dictation pays the model load time.
After 10 minutes without a dictation the model is released again.
Set `BLITZTEXT_MODEL_CACHE_SECONDS` (e.g. in `~/.config/blitztext-linux/secrets.env`) to change the idle time; `0` disables the cache and reloads the model for every dictation (lowest idle RAM, slowest response).

## Notes

- No separate WhisperKit/CoreML cache directory is used on Linux.
- The Linux transcription path is CPU-oriented and meant to work with the repo's current `run.sh` launcher.
- The original macOS version used a different local-model story (WhisperKit/CoreML); that is not part of this Linux repository.

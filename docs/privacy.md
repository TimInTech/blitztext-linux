# Privacy Notes

## BlitztextLinux

BlitztextLinux stores only the configured API-key environment-variable name in:

```text
~/.config/blitztext-linux/config.json
```

That file is written with restrictive permissions (`0600`) so only the current user can read it. The API key itself is read from the configured environment variable or from `~/.config/blitztext-linux/secrets.env`, which must use permissions `0600`.

## Data flow

- Local transcription workflows stay on the machine.
- The `openrouter` and `openai-cloud` transcription backends send the recorded audio to OpenRouter or OpenAI. The main window's *Local* mode and the dedicated *Local* tray/hotkey workflow never use them: they retain a configured local backend or use `faster-whisper` instead of a configured cloud backend. Explicit cloud-transcription tray/hotkey actions remain available.
- LLM workflows optionally send the transcribed text to OpenAI, OpenRouter, or a configured custom endpoint for rewriting.
- Temporary audio files are created during processing and are removed when the workflow finishes or is cancelled.
- Workflow output may be placed on the clipboard so you can paste it into another app.
- Read aloud keeps generated speech per paragraph in `/run/user/<UID>/blitztext-linux/tts-cache/` (directory `0700`, files `0600`, at most 256 MB, oldest entries removed first) so replay and export do not synthesize the same text again. File names are SHA-256 hashes; the text itself is not stored. `/run/user/<UID>` (the usual `$XDG_RUNTIME_DIR`) is a per-user tmpfs that is cleared on logout; it is only used after checking owner and mode, otherwise a private `0700` folder in the system temp directory is used. With OpenAI Cloud TTS, only paragraphs that are not cached yet are sent to OpenAI.

## Sensitive content

Do not store secrets in custom prompts, notes, or other free-text fields.
If you work with sensitive content, review the repository code, your OpenAI account settings, and your own privacy requirements first.

## Legacy macOS note

The old macOS preview stored its API key in Keychain. That is not the Linux storage model.

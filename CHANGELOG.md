# Changelog

All notable changes to Blitztext Linux are documented in this file.

The format follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/).
Details of the older releases are in the release notes at the end of
[README.md](README.md).

## [Unreleased]

### Added

- **Audio import in the reader window:** an "Import audio …" button and drag and drop
  in the read-aloud window open the same import dialog as the main window.
- **Prompt generator:** turns a dictated or pasted task into an editable prompt
  for Claude Code, OpenAI Codex, Google Antigravity, Gemini / AI Studio, Hermes
  Agent or a generic target. Modes *Improve*, *Shorten* and *Open*, optional
  *Deepen* with analysis, and *Bundle checks* working rules. Opens with the new
  prompt button, <kbd>Ctrl</kbd>+<kbd>P</kbd> or the tray entry; only an
  explicit copy touches the clipboard. See `docs/prompt-targets.md`.
- **Agent start:** copy-only terminal command for `claude`, `codex`, `agy`,
  `gemini` and `hermes` from saved workspaces and profiles (new **Settings →
  Agents** tab), with command preview, <kbd>Ctrl</kbd>+<kbd>Shift</kbd>+<kbd>A</kbd>
  and a tray entry. Blitztext never runs the command. See `docs/agent-launch.md`.
- **Dictation collections:** named Markdown collections (local folder or
  Obsidian vault), a collection picker next to the collect switch, an editor
  window (<kbd>Ctrl</kbd>+<kbd>Shift</kbd>+<kbd>K</kbd>) with conflict handling,
  and hand-over to the prompt generator and the Compose window.
- **Commands menu:** copy-only terminal commands from a Markdown file, in the
  tray menu; entries with a suspected secret are hidden.
- **Settings export/import** in **Settings → General**, with an *Old → New*
  review, a separate confirmation for cloud connections and a backup of the
  previous `config.json`. See `docs/snippets-and-settings-transfer.md`.
- **Audio import:** drop voice messages and other audio files (`.ogg`, `.opus`,
  `.m4a`, `.mp3`, `.wav`) onto the main window to transcribe them locally, in an
  order you can change, and the command line option `--transcribe`. WhatsApp
  file names are ordered by date and time. See `docs/audio-import.md`.
- **Single instance:** a second start shows the running window instead of
  opening another tray icon.
- README screenshots at twice the resolution, new screenshots for the added
  features and a demo GIF that includes the prompt generator; the generator
  scripts run in a throw-away HOME without real configuration or keys.
- Redesigned README demo: the real windows on a calm charcoal background with
  eased transitions, live recording waves, the result card and a camera move
  onto the generated prompt; no mock target window or taskbar. The website
  plays it as MP4/WebM with the GIF as fallback.

### Fixed

- Quitting with <kbd>Ctrl</kbd>+<kbd>C</kbd> or `SIGTERM` (for example
  `systemctl --user stop`) now shuts Blitztext down cleanly.
- Prompt generation stays responsive after *Cancel*, and an edited prompt is not
  replaced without asking.
- The collections editor detects outdated saves, keeps unsaved changes when the
  list is reloaded, and requires an existing vault folder.
- Contradicting rules in the generated prompts were resolved and the dictation
  is delimited in the request.
- Settings import validates the data it receives before changing anything.

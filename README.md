<div align="center">
  <h1>Blitztext Linux</h1>
  <p><strong>Your local AI voice assistant for Linux desktops on Wayland</strong></p>

  <p>
    <a href="https://timintech.github.io/blitztext-linux/"><img src="https://img.shields.io/badge/🌐_Website-blitztext--linux-2ea44f?style=for-the-badge" alt="Website"></a>
  </p>

  <p>
    <a href="https://github.com/TimInTech/blitztext-linux/actions/workflows/blitztext-linux-ci.yml"><img src="https://github.com/TimInTech/blitztext-linux/actions/workflows/blitztext-linux-ci.yml/badge.svg" alt="Blitztext Linux CI"></a>
    <a href="LICENSE"><img src="https://img.shields.io/badge/License-MIT-yellow.svg" alt="License: MIT"></a>
    <img src="https://img.shields.io/badge/Platform-Ubuntu%2FKubuntu%20%2B%20Wayland-blue" alt="Platform">
  </p>
  <p><strong>🇬🇧 English</strong> | <a href="README.de.md">🇩🇪 Deutsch</a></p>
  <p><i>Record speech via hotkey, transcribe locally or online, optionally rewrite it with an LLM, and paste it directly into the active application.</i></p>
  <p><strong>🔗 Website: <a href="https://timintech.github.io/blitztext-linux/">timintech.github.io/blitztext-linux</a></strong></p>
</div>

<div align="center">
  <img src="website/public/screenshots/demo-en.gif" alt="Demo: hold Alt and speak while gold waves follow your voice; Blitztext transcribes locally, shows the result card and pastes the text into the active application; then Ctrl+P opens the prompt window, which turns the dictation into a copyable agent prompt" width="720">
  <br>
  <sub>Hold <kbd>Alt</kbd> (default hotkey), speak, release — the transcript lands directly in the active application. Then <kbd>Ctrl</kbd>+<kbd>P</kbd> turns it into a prompt for your coding agent.</sub>
</div>

> [!IMPORTANT]
> **Standalone Linux port:** This repository contains exclusively the Linux port of Blitztext – a standalone Python 3/PyQt6 implementation developed on **KDE Plasma with Wayland** and also verified natively on **Ubuntu 26.04 GNOME with Wayland**. For the original macOS version, please visit the [official main repository](https://github.com/cmagnussen/blitztext-app).

---

## Purpose

Blitztext Linux is a hotkey-driven voice assistant that turns speech into text and pastes it directly into whatever application has focus. Transcription runs locally via Whisper by default; an LLM step is optional and only used when you explicitly pick one of the AI workflows (rephrase, tone filter, emoji enrichment) or the Compose window. Everything is designed to stay on your machine unless you deliberately opt into a cloud provider (OpenAI, OpenRouter, or a custom OpenAI-compatible endpoint) for LLM or cloud transcription features.

---

## Features

- **Multilingual interface (EN/DE):** Switch the app interface between German and English under **Settings → General → "Interface language"** (takes effect after restarting the app).
- **Compose window:** Type, paste, or dictate any text, pick a text action, and let the AI rewrite it — no microphone needed. Includes tone selector, custom instruction with prompt inspection, variant navigation, and signature support.
- **Prompt generator:** Turn a dictated or pasted task into an editable prompt for a coding agent (Claude Code, Codex, Antigravity, Gemini, Hermes or generic). See [Prompt generator](#prompt-generator).
- **Agent start:** Build a copy-only terminal command for a coding agent from a saved workspace and profile; Blitztext never runs it. See [Start a coding agent](#start-a-coding-agent).
- **Dictation collections:** Collect dictations in named Markdown files, locally or in an Obsidian vault, and edit them in a small editor. See [Dictation collections](#dictation-collections).
- **Commands menu:** Copy saved terminal commands from a Markdown file via the tray. See [Commands menu](#commands-menu).
- **Settings export/import:** Move your settings (without API keys) to another computer with a change preview. See [Settings export and import](#settings-export-and-import).
- **Single instance:** Starting Blitztext a second time shows the running window instead of opening another tray icon.
- **OpenRouter & custom LLM endpoints:** Use OpenRouter or any OpenAI-compatible API as an alternative to OpenAI for all AI workflows.
- **Audio export:** Save read-aloud output as MP3, Ogg Opus, or WAV directly from the player; already generated audio is reused instead of being synthesized again.
- **Audio import:** Drop voice messages and other audio files onto the main window to transcribe them locally in a chosen order; see [docs/audio-import.md](docs/audio-import.md).
- **Custom names / terms:** Extend the AI's vocabulary with your own terms, names, or technical words for perfect transcriptions.
- **Local transcript cleanup:** Before pasting or rewriting, hesitation sounds („äh“) and stutters are removed, words that spell one of your terms with the same letters get your spelling („Blitz Text“ → „Blitztext“), and optional fixed rules from `workflows.replacements` in `config.json` (`{"spoken": "n acht n", "written": "n8n"}`) are applied. No AI involved, nothing else is changed.
- **Global hotkeys:** Record from anywhere in the system at any time.
- **Auto-paste:** Detects speech and pastes it right where your cursor is.
- **LLM-powered workflows:** Let the AI rephrase your sentences professionally, filter them emotionally, or enrich them with fitting emojis.
- **Local processing:** Optionally 100% offline for full privacy.

### The 5 workflows and hotkeys

Blitztext registers global hotkeys via `evdev`. With these combinations you have full control:

| Workflow | Hotkey | LLM? | Description |
| :--- | :--- | :---: | :--- |
| **Dictate** | <kbd>Alt</kbd> (hold) | ❌ | Default: records while the key is held, transcribes, and pastes the text. Very short presses below 150 ms are discarded as accidental taps in hold mode. Recording key and hold/toggle mode are configurable under **Settings → Speech Recognition**. |
| **Dictate · local** | <kbd>Meta</kbd> + <kbd>Shift</kbd> + <kbd>H</kbd> | ❌ | Forces a pure **offline transcription**. |
| **Dictate & improve** | <kbd>Meta</kbd> + <kbd>Shift</kbd> + <kbd>T</kbd> | ✅ | Transcribes and rewrites the result with the selected text action. |
| **Make it factual** | <kbd>Meta</kbd> + <kbd>Shift</kbd> + <kbd>D</kbd> | ✅ | Emotional release: turns frustration into a matter-of-fact message. |
| **Add emojis** | <kbd>Meta</kbd> + <kbd>Shift</kbd> + <kbd>E</kbd> | ✅ | Enriches your message with fitting emojis. |

> [!NOTE]
> **LLM workflows** (`Dictate & improve`, `Make it factual`, `Add emojis`) require a valid **API key**. See [Secrets](#secrets) below for how to configure it. Without a key, these functions are disabled in the menu and via hotkeys, or result in an error message.

### AI workflows

The AI workflows help with phrasing, tone, and emojis. You'll find the relevant settings under **Settings → Text & AI**:

<div align="center">
  <img src="website/public/screenshots/settings-ai-en.png" alt="Settings: Text &amp; AI" width="480">
  <br><br>
</div>

> [!IMPORTANT]
> **“API key environment” is not an input field for the secret API key.** Enter
> only the environment-variable name there, such as `OPENAI_API_KEY` for OpenAI
> or `OPENROUTER_API_KEY` for OpenRouter. Saving the settings does not write the
> actual key to `config.json` or automatically create another file for it.
> Store the key separately in `~/.config/blitztext-linux/secrets.env`; `./run.sh`
> and the systemd user service load that file on the next start. See
> [Secrets](#secrets) for the complete file format and permission instructions.

**LLM providers.** Blitztext supports three provider modes, selectable under **Settings → Text & AI → "LLM provider"**:

| Provider | When to use |
| :--- | :--- |
| **OpenAI** (default) | Standard OpenAI API with `gpt-6-luna` or any other model. |
| **OpenRouter** | Access hundreds of models via a single API key (`OPENROUTER_API_KEY`). Base URL: `https://openrouter.ai/api/v1`. |
| **Custom endpoint** | Any OpenAI-compatible API — set "Base URL" and "LLM model" to match your provider. |

For OpenRouter, set `base_url` to `https://openrouter.ai/api/v1` and choose your model (e.g. `openai/gpt-6-luna`). The API key environment variable name is configured under "API key environment".

**Text actions.** Rewriting is built around five clearly separated actions. You select them under **Settings → Text & AI → "Text action"**, in the Compose window, or in the ⋯ menu of the main widget:

| Text action | Effect |
| --- | --- |
| **Improve text** | Default: cleanly formatted text with corrected grammar and punctuation; the selected **target tone** applies. |
| **Shorten** | Removes filler words, repetitions, and detours while keeping every essential piece of information. |
| **Expand** | Turns notes and fragments into coherent prose — without adding new facts. |
| **Change tone** | Changes the tone only (casual / neutral / professional) and leaves content, language, and intent untouched. |
| **Custom instruction** | Your own instruction from the Compose window ("How should your text sound?"). **Save & use for dictation** also applies it to the Dictate & improve workflow. |

> The **target tone** applies to **Improve text** and **Change tone**. Older configurations with the previous nine writing-style presets are migrated automatically to the closest action (e.g. "Email – formal" → **Change tone**, professional). Custom names/terms are preserved in every action.

### Compose window

The **Compose window** (`✍ Edit text…` in the tray menu or the pen button in the main widget) lets you draft, rewrite, and refine text using the AI — without recording your voice. It is ideal for polishing emails, notes, or messages before pasting them anywhere.

<div align="center">
  <br>
  <img src="website/public/screenshots/compose-en.png" alt="Compose window" width="540">
  <br><br>
</div>

**How to open:** Click the tray icon → **✍ Edit text…** or click the gold pen button in the main window widget.

**What you can do in the Compose window:**

| Element | Description |
| :--- | :--- |
| **Text action selector** | Choose between *Improve text*, *Shorten*, *Expand*, *Change tone*, or *Custom instruction*. |
| **Tone selector** | Appears dynamically when *Change tone* is selected (Casual, Neutral, Professional). |
| **Custom instruction …** | Expands an inline prompt editor (*"How should your text sound?"*). **Improve** uses this instruction for the current draft; **Save & use for dictation** persists it for future sessions and selects it for dictation workflows. |
| **Inspect prompt** | Inspect the exact system prompt and instructions before submitting to the LLM. |
| **Route voice input here** | When checked, active voice dictations are inserted directly into the draft field instead of being pasted to the active application. |
| **Draft (left pane)** | Type, paste, or dictate the text you want to rewrite. |
| **Result (right pane)** | Shows the AI-generated output side by side with your draft. |
| **Variant navigation** | The results generated in this session stay available — step through them with the ‹ › arrows above the result pane. |
| **Copy** | Copies the generated result to the clipboard. |
| **Insert & Close** | Pastes the result directly into the active application and closes the compose window. |

<div align="center">
  <br>
  <img src="website/public/screenshots/compose-prompt-en.png" alt="Compose window with custom prompt inspection" width="540">
  <br>
  <sub>Inspect and edit the LLM instruction directly inside the Compose window.</sub>
  <br><br>
</div>

> [!NOTE]
> Signature and custom preset text are configured under **Settings → General**. Set "Compose Window Signature" and toggle "Auto-append after generation" if you want your signature automatically added to every result. Common AI placeholders (like `[Your Name]`) are cleanly replaced.

### Prompt generator

The prompt generator turns a dictated or pasted task into a prompt for a coding agent. Open it with the prompt button in the main window, <kbd>Ctrl</kbd>+<kbd>P</kbd> (works from every Blitztext window) or **Prompt from dictation** in the tray menu.

<div align="center">
  <br>
  <img src="website/public/screenshots/prompt-en.png" alt="Prompt window with a dictated task, the analysis and the generated prompt" width="560">
  <br>
  <sub>Sample text; the result comes from your configured AI provider.</sub>
  <br><br>
</div>

- **Task:** Dictate locally (**Dictate locally**), load the **Last dictation**, or type or paste text. Further dictations are appended to your draft.
- **Target:** General, Claude Code, OpenAI Codex, Google Antigravity, Gemini / AI Studio or Hermes Agent — each target has its own prompt profile (see [docs/prompt-targets.md](docs/prompt-targets.md)).
- **Options:** *Improve*, *Shorten* and *Open* shape the wording; *Deepen* adds a section with suggested material, methods and independent checks, *Show analysis* shows the four guiding answers behind it, and *Bundle checks* adds working rules for one combined check at the end.
- **Result:** The prompt is editable. **Copy prompt** (<kbd>Ctrl</kbd>+<kbd>Shift</kbd>+<kbd>C</kbd>) is the only action that touches the clipboard — Blitztext sends the prompt to no agent. Re-generating asks before it replaces a prompt you edited.

Generating needs an AI provider with a model and key (**Settings → Text & AI**); the task text is sent to that provider. Dictating into the window works without one.

### Start a coding agent

**Start agent** builds a terminal command for an interactive coding agent. Blitztext only copies it; you review it and paste it into your own terminal.

<div align="center">
  <br>
  <img src="website/public/screenshots/agent-en.png" alt="Agent start dialog with workspace, profile and command preview" width="480">
  <br><br>
</div>

1. Under **Settings → Agents**, add a workspace (main folder plus optional extra folders) and a profile (agent CLI, model, effort, read-only or full-rights mode, environment variables).
2. Open **Start agent** from the tray menu, the style menu in the main window or with <kbd>Ctrl</kbd>+<kbd>Shift</kbd>+<kbd>A</kbd>. Choose workspace and profile; a prompt from the prompt window is prefilled and can be changed.
3. Check the command preview, then **Copy command**. For Hermes, which takes no start prompt, **Copy prompt** copies it separately.

Supported agent CLIs: `claude`, `codex`, `agy` (Google Antigravity), `gemini` and `hermes`. Details and the option reference: [docs/agent-launch.md](docs/agent-launch.md) (German).

### Dictation collections

Instead of the plain history, dictations can be collected in named collections — one Markdown file per collection, with a timestamp for every entry.

<div align="center">
  <br>
  <img src="website/public/screenshots/collections-en.png" alt="Collections editor with the sample collection Project ideas" width="560">
  <br><br>
</div>

- **Collect:** Switch on the collect switch in the main window (or **Collect dictations** in the tray menu) and pick a collection with the arrow next to it. *History (default)* keeps the previous behaviour.
- **Storage:** **Settings → General → Collections**: a local folder (default `~/Blitztext-Notizen/Sammlungen`) or a subfolder of an existing Obsidian vault. If saving fails, the dictation stays in the history and on the clipboard.
- **Editor:** <kbd>Ctrl</kbd>+<kbd>Shift</kbd>+<kbd>K</kbd> or **Edit collections…** in the picker. Create, rename and edit collections, set the active one (**Collect here**), save with <kbd>Ctrl</kbd>+<kbd>S</kbd>, open the file in Obsidian (vault storage), or send the text to the prompt generator (**Use as prompt**) or the Compose window (**In text editor**). If a dictation changes the file while you edit, you choose on save.

### Commands menu

**Commands** in the tray menu lists terminal commands from a Markdown file (`## Group`, `### Title`, first code block = command). Selecting an entry copies the command; Blitztext never runs or pastes it, and entries that look like they contain a secret are hidden. The file is `~/.config/blitztext-linux/snippets.md` (created with examples on first use) or a file in your vault.

<div align="center">
  <br>
  <img src="website/public/screenshots/tray-commands-en.png" alt="Commands menu with the groups Docker and Git" width="380">
  <br><br>
</div>

### Settings export and import

**Settings → General → Export… / Import…** moves your configuration to another computer.

<div align="center">
  <br>
  <img src="website/public/screenshots/settings-transfer-en.png" alt="Settings: General tab with Export and Import buttons" width="420">
  <br><br>
</div>

The JSON file never contains API key values (only the names of the environment variables), history, audio or collections. Import first shows every change as *Old → New*; cloud connections need a separate confirmation. Before applying, the previous `config.json` is saved as `config.json.bak-<timestamp>`. Details: [docs/snippets-and-settings-transfer.md](docs/snippets-and-settings-transfer.md).

### Keyboard shortcuts

In-app shortcuts (the global recording hotkeys are listed [above](#the-5-workflows-and-hotkeys)):

| Where | Shortcut | Action |
| :--- | :--- | :--- |
| Main window | <kbd>Ctrl</kbd>+<kbd>E</kbd> | Open the Compose window |
| Any Blitztext window | <kbd>Ctrl</kbd>+<kbd>P</kbd> | Open the prompt generator |
| Main window | <kbd>Ctrl</kbd>+<kbd>Shift</kbd>+<kbd>A</kbd> | Open **Start agent** |
| Main window | <kbd>Ctrl</kbd>+<kbd>Shift</kbd>+<kbd>K</kbd> | Open the collections editor |
| Prompt window | <kbd>Ctrl</kbd>+<kbd>Enter</kbd> / <kbd>Ctrl</kbd>+<kbd>Shift</kbd>+<kbd>C</kbd> | Generate prompt / copy prompt |
| Collections editor | <kbd>Ctrl</kbd>+<kbd>S</kbd> | Save the collection |
| Compose window | <kbd>Ctrl</kbd>+<kbd>Enter</kbd> | Improve (draft pane) / insert (result pane) |
| Read-aloud window | <kbd>Ctrl</kbd>+<kbd>Space</kbd>, <kbd>Alt</kbd>+<kbd>←</kbd>/<kbd>→</kbd>, <kbd>Ctrl</kbd>+<kbd>E</kbd> | Play/pause, skip 10 s, export |
| History window | <kbd>Esc</kbd> | Close |

More documentation: [docs/agent-launch.md](docs/agent-launch.md) · [docs/prompt-targets.md](docs/prompt-targets.md) · [docs/snippets-and-settings-transfer.md](docs/snippets-and-settings-transfer.md) · [docs/audio-import.md](docs/audio-import.md)

### Tray icon and context menu

The microphone in the system tray is your indicator of the current state:

<div align="center">
  <table>
    <tr>
      <td align="center" width="25%">
        <img src="website/public/screenshots/tray-idle.png" width="60"><br><br>
        <b>Green</b> (IDLE)<br>
        <i>Ready — waiting for your action.</i>
      </td>
      <td align="center" width="25%">
        <img src="website/public/screenshots/tray-recording.png" width="60"><br><br>
        <b>Red</b> (RECORDING)<br>
        <i>Recording is actively running.</i>
      </td>
      <td align="center" width="25%">
        <img src="website/public/screenshots/tray-processing.png" width="60"><br><br>
        <b>Orange</b> (TRANSCRIBING)<br>
        <i>Magic in progress (transcription / AI rephrasing).</i>
      </td>
      <td align="center" width="25%">
        <img src="website/public/screenshots/tray-error.png" width="60"><br><br>
        <b>Gray</b> (ERROR)<br>
        <i>Oops, something went wrong.</i>
      </td>
    </tr>
  </table>
</div>

The tray context menu gives you quick access to all workflows, the compose window, the prompt generator, agent start, text actions, dictation mode and collections, history, read aloud, the commands menu and settings:

<div align="center">
  <br>
  <img src="website/public/screenshots/tray-menu-en.png" alt="Tray context menu" width="300">
  <br><br>
</div>

> [!NOTE]
> If no tray area is available in the desktop environment, the icon falls back to the system theme `audio-input-microphone`; the color coding may then not apply.

### Main window: Single-panel widget

The main window is a compact, frameless desktop widget with a consistent dark look, gold accents, and immediate visual feedback:

<div align="center">
  <table>
    <tr>
      <td align="center" width="25%">
        <img src="website/public/screenshots/main-idle-en.png" width="170"><br><br>
        <b>Idle</b><br>
        <i>Ready, standing by for input.</i>
      </td>
      <td align="center" width="25%">
        <img src="website/public/screenshots/main-recording-en.png" width="170"><br><br>
        <b>Recording</b><br>
        <i>Live timer and stereo wave bars.</i>
      </td>
      <td align="center" width="25%">
        <img src="website/public/screenshots/main-processing-en.png" width="170"><br><br>
        <b>Processing</b><br>
        <i>Animated gold spinning ring.</i>
      </td>
      <td align="center" width="25%">
        <img src="website/public/screenshots/main-menu-en.png" width="170"><br><br>
        <b>Options menu</b><br>
        <i>Details for the chosen side: action, style, AI provider, Whisper model.</i>
      </td>
    </tr>
  </table>
</div>

- **Central gold microphone:** Prominent circular button with metallic gradient and lightning bolt cut-out. Click to toggle recording on and off.
- **Dynamic visual feedback:**
  - **Idle:** Green status dot with duration counter (`Ready: 00:00`).
  - **Recording:** Amber indicator, live recording timer, and animated stereo wave bars flanking the mic.
  - **Processing:** Rotating gold progress ring around the microphone (`Transcribing…`).
- **Local | With AI** – Clicking Local keeps speech recognition on your computer. With AI and the transcription hotkey use the configured backend, which may send audio to the cloud. The monitor or cloud icon shows where audio goes. Hover for the model and backend. With AI then sends the text to your AI provider.
- **Action and style** – Choose an action directly under With AI. For Improve, the adjacent style menu also lets you edit your custom instruction.
- **Tool row:**
  - ✍ **Compose button** (highlighted pen icon): Opens the Compose window for drafting and rewriting.
  - 🕒 **History button** (with counter badge): Opens the transcript history with recent entries.
  - 🔊 **Read aloud button** (speaker icon): Opens the TTS window to synthesize speech.
  - **Prompt button** (chat bubble with a prompt sign): Opens the [prompt generator](#prompt-generator) (<kbd>Ctrl</kbd>+<kbd>P</kbd>).
- **Collect switch** collects dictations; the arrow next to it picks a [collection](#dictation-collections). During recording, Discard takes its place.
- **Settings gear** – Speech Recognition contains the backend, Whisper model and language. For larger models, confirm the potential download when saving. Text & AI contains the provider, model name, endpoint and key variable. Switching providers requires the matching key. Test connection sends fixed test text to the selected provider and may incur charges.
- **Help button** (question mark) – Short overview of the functions, your record key and the keyboard shortcuts.

*The widget opens at startup, via the tray entry **Show window**, or by clicking the tray icon. Closing only hides the widget — the app keeps running in the background tray.*

### Dictation, history, and read-aloud

In addition to the workflows, the tool offers three convenience functions:

<div align="center">
  <br>
  <img src="website/public/screenshots/history-en.png" alt="History" width="320">
  &nbsp;&nbsp;
  <img src="website/public/screenshots/tts-en.png" alt="Read aloud" width="340">
  <br><br>
</div>

| Menu item | Description |
| :--- | :--- |
| **Dictation mode** | Toggle. When active, all transcripts are collected as dictation entries and each saved as a Markdown file. The history then shows a **Merge** button that combines all entries and copies them to the clipboard. |
| **History…** | Opens a window with the most recent transcripts. Per entry: copy to clipboard or delete. A **Close** button or <kbd>Esc</kbd> closes the window. |
| **Read aloud…** | Reads any text aloud to you — locally via **Piper TTS** (voice selection included). The player offers play/pause, ±10 s, a seekable progress bar, speed, and highlights the paragraph being read. **Export** (MP3, Ogg Opus, WAV) reuses the audio that was already generated: each paragraph is synthesized only once per voice and speed, also for replay; seeking only moves within generated audio. Audio is cached in the per-user runtime directory (limit 256 MiB, cleared at logout; details in [docs/read-aloud.md](docs/read-aloud.md)). Shortcuts: <kbd>Ctrl</kbd>+<kbd>Space</kbd> play/pause, <kbd>Alt</kbd>+<kbd>←</kbd>/<kbd>→</kbd> skip, <kbd>Ctrl</kbd>+<kbd>E</kbd> export. |

> [!NOTE]
> **Dictation notes** are written exclusively into a folder **inside the home directory** (protection against path traversal), with permissions `0o600`.

> [!IMPORTANT]
> **Piper TTS** must be installed for the read-aloud function (as well as voices):
> ```bash
> .venv/bin/pip install piper-tts
> # Place voices (.onnx + .onnx.json) into ~/.local/share/piper-voices/
> ```
> If Piper or a voice is missing, the read-aloud window shows an installation hint; all other functions remain usable. Optional desktop notifications use `notify-send` (package `libnotify-bin`).

> [!NOTE]
> OpenAI cloud read-aloud was removed in v0.9.2 because OpenAI retires `gpt-4o-mini-tts` on 2027-01-06 and the replacement may not read the text word for word. Read aloud now always uses Piper, locally.

---

## Installation & Start

### Quick install (recommended)

The easiest way to set up Blitztext on your system:

```bash
sudo apt install git
git clone https://github.com/TimInTech/blitztext-linux.git
cd blitztext-linux
bash scripts/install.sh
```

`git` is not preinstalled on Ubuntu Desktop 24.04; on Kubuntu the first line changes nothing.

**What does the script do?**
It handles everything automatically and can be re-run from the same checkout:
1. Checks your system (Ubuntu/Debian) & Python version.
2. Installs missing system packages (incl. `pipx`).
3. Prompts for the operating mode: global hotkeys with `input` group, or window/tray only without global hotkeys.
4. Sets up a `.venv` environment and installs `openai-whisper`/`faster-whisper`.
5. Prepares `ydotool.service`, installs the systemd user service, and enables it
   for autostart without starting it immediately.

> **Existing service:** step 5 overwrites `~/.config/systemd/user/blitztext-linux.service` without asking or making a backup, then runs `systemctl --user daemon-reload`, which can end a running Blitztext. Re-running it in the same checkout writes an identical file; running it from a second checkout points the service at that checkout. If you already run Blitztext as a service, stop it first (`systemctl --user stop blitztext-linux`) and copy the old unit file if you want to keep it. `install.sh` has no option to skip the service; to install without touching it, use the manual installation below (it sets up no service).

### After installation

1. **Restart required only if you chose hotkey mode** (or log out/in) so the `input` group becomes active. Then verify:
   ```bash
   bash scripts/verify.sh
   ```
2. **Test manually:**
   ```bash
   ./run.sh
   ```
   `run.sh` loads `~/.config/blitztext-linux/secrets.env` from your real `$HOME`; create that file first if you want cloud features (see [Secrets](#secrets)). To test with a different `HOME`, start `.venv/bin/python app/blitztext_linux.py` directly instead.
   *(Does the tray icon appear and do the hotkeys respond? Then everything went smoothly!)*

   In an X11 session (e.g. "Ubuntu on Xorg"), Qt 6.5 or newer needs `libxcb-cursor0`, which Ubuntu Desktop 24.04 does not ship; `scripts/install.sh` installs it. If `./run.sh` still aborts with `xcb-cursor0 or libxcb-cursor0 is needed`, install it with `sudo apt install libxcb-cursor0`. Wayland sessions do not need it.
3. **Close the manual test app, then start the already enabled autostart service:**
   ```bash
   systemctl --user start blitztext-linux
   ```

Coding-agent CLIs (Claude Code, Codex, Antigravity, Gemini, Hermes) are not part of the installation; install the ones you want separately (see [Start a coding agent](#start-a-coding-agent)).

> **Ubuntu 26.04 GNOME / Wayland status (verified 2026-08-10):** A clean
> installation on Python 3.14.4 passed `scripts/verify.sh` with 17 PASS, 0 FAIL,
> 0 WARN before the first user configuration and 18 PASS, 0 FAIL, 0 WARN
> afterwards. The main window, GNOME AppIndicator tray, audio recording, local
> `openai-whisper` transcription, the global Left-Alt hotkey, Wayland clipboard,
> `ydotool` auto-paste, and systemd user-service autostart were all exercised in
> the real desktop session. This verification applies to the native install,
> not the experimental Flatpak manifest.

<details>
<summary><b>Disable autostart again</b></summary>

```bash
systemctl --user stop blitztext-linux
systemctl --user disable blitztext-linux
```
</details>

<details>
<summary><b>Manual installation (diagnostics / experts)</b></summary>

In case you want to debug specifically instead of using `scripts/install.sh`:

**1. System packages (apt)**
```bash
sudo apt install pulseaudio-utils wl-clipboard xclip ydotool ffmpeg python3-venv python3-evdev build-essential python3-dev socat pipx libxcb-cursor0
```

| Package | Purpose |
| :--- | :--- |
| `pulseaudio-utils` | `parec` for audio recording via PulseAudio/PipeWire |
| `wl-clipboard` / `xclip` | Clipboard under Wayland (`wl-copy`) or X11 fallback |
| `ydotool` | Simulates automatic pasting when `ydotoold` is running. Ubuntu 24.04's apt package for ydotool 0.1.8 contains only the client, so an additional daemon is needed. Blitztext uses symbolic shortcuts with 0.1.8 and raw keycodes with ydotool ≥ 1.0. |
| `ffmpeg` | Audio conversions |
| `python3-evdev` | Input device access for the system-wide hotkey daemon |
| `socat` | Optional socket communication |
| `pipx` | Isolated installation of Whisper engines |
| `libxcb-cursor0` | Required by Qt ≥ 6.5 for the X11 (`xcb`) platform plugin |

**2. Grant evdev permissions**
```bash
sudo usermod -aG input $USER
```

**3. Virtual environment & Python packages**
Install the CPU-only PyTorch wheel first inside the venv to avoid accidentally downloading large CUDA wheels:
```bash
python3 -m venv .venv
source .venv/bin/activate
pip install --upgrade pip
pip install --index-url https://download.pytorch.org/whl/cpu torch
pip install "PyQt6>=6.4.0" "evdev>=1.6.0" "openai>=1.55.3" "pytest>=7.3.2" openai-whisper faster-whisper "av<19" "setuptools>=84.1.0"
```

This is the same list `scripts/install.sh` uses. The minimum versions are the lowest ones that pass the test suite with `-W error::DeprecationWarning` (Python 3.12 and 3.14). `av<19` is needed because PyAV 19 removed an argument that faster-whisper still passes (local transcription fails with `open() got an unexpected keyword argument 'metadata_errors'`). `setuptools>=84.1.0` is needed because torch requires it from Python 3.12 and the PyTorch CPU index only offers an old version with known vulnerabilities. Older PyQt6 lacks `QFormLayout.setRowVisible`; older openai fails with current httpx (`unexpected keyword argument 'proxies'`). The tests mock transcription, so they set no minimum for `openai-whisper`, `faster-whisper` or `torch`.

The manual route installs no systemd service; start the app with `./run.sh` (or set up your own unit based on `systemd/blitztext-linux.service`).

**4. Whisper engine as an alternative via pipx**
If you want to install `openai-whisper` decoupled from the venv, use the
available system interpreter. The verified Ubuntu 26.04 path uses the project
venv with Python 3.14.4, so pipx is not required there:
```bash
pipx install --python "$(command -v python3)" --pip-args="--extra-index-url https://download.pytorch.org/whl/cpu" openai-whisper
pipx inject --pip-args="--extra-index-url https://download.pytorch.org/whl/cpu" openai-whisper faster-whisper   # optional, for accelerated execution
```
Without the extra index, pip pulls the CUDA build of PyTorch (about 3 GB download including the `nvidia-*` packages); with it, the CPU build is installed.

**5. Check ydotool**
```bash
systemctl --user start ydotool.service
```
If `apt` only provides ydotool 0.1.x (Ubuntu 24.04/22.04), build ydotool ≥ 1.0 from source:
```bash
sudo apt install cmake build-essential scdoc git
git clone --depth 1 --branch v1.0.4 https://github.com/ReimuNotMoe/ydotool.git
(cd ydotool && cmake -B build -DCMAKE_BUILD_TYPE=Release && make -C build && sudo make -C build install)
systemctl --user enable --now ydotool.service   # uses /usr/local/bin/ydotoold
```

**6. Start the application**
```bash
./run.sh
```
</details>

---

## Discard a recording

While recording, **Discard** is visible next to the recording controls and in the tray menu. It stops capture and deletes the temporary audio without starting transcription or AI processing. **Stop** still finishes the recording and processes it. Discarding does not clear existing text or history.

## Updates from Settings

Open **Settings → Updates → Check for updates**, then **Download and install update**. Public stable GitHub releases are checked without a GitHub account, token, Git installation, or `git pull`. Checking is manual; nothing is downloaded when you merely open Settings. After installation, quit and reopen Blitztext to use the new version.

Updates are prepared separately in your user data directory. Configuration, credentials and model caches stay in their existing locations. A download or preparation failure keeps the previous version selected. The first preparation can take several minutes and requires free disk space for a separate Python environment. The initial installation still supplies system packages; an app update does not request administrator permissions or rerun `install.sh`.

This update channel requires a version that already includes the updater. Older installations need to acquire that version once through the existing installation path. Experimental Flatpak builds use their packaging channel instead.

Release maintainers: publish a stable release with a `vX.Y.Z` tag matching `app/__init__.py`. The release workflow builds and attaches the versioned update archive and checksum. Until those assets are attached, the app reports that the release is not yet available for installation. See [release update details](docs/release-updates.md) for packaging and recovery.

## Configuration

Everything is stored locally under `~/.config/blitztext-linux/config.json` (or `$XDG_CONFIG_HOME/blitztext-linux/config.json` if `XDG_CONFIG_HOME` is set to an absolute path). This file holds no secrets — the OpenAI/OpenRouter key is read from an environment variable (see [Secrets](#secrets)). The configuration file can be opened directly from the settings: **Settings → General → "Open configuration file"**.

The settings dialog includes Speech Recognition, Text & AI, General, and Updates:

<div align="center">
  <img src="website/public/screenshots/settings-speech-en.png" alt="Settings: Speech Recognition" width="480">
  <br><i>Speech Recognition — Whisper model, backend, language, hotkey mode, and recording key.</i><br><br>
  <img src="website/public/screenshots/settings-ai-en.png" alt="Settings: Text &amp; AI" width="480">
  <br><i>Text &amp; AI — system prompt, API key environment, LLM provider, base URL, model, text action, and emoji density.</i><br><br>
  <img src="website/public/screenshots/settings-general-en.png" alt="Settings: General" width="480">
  <br><i>General — Auto-Paste, dictation folder, history size, interface language, and signature.</i><br><br>
</div>

> [!IMPORTANT]
> The configuration file is automatically saved with restrictive file permissions (**`0o600` / `chmod 600`**).

<details>
<summary><b>Example configuration & field explanation</b></summary>

```json
{
  "model": "base",
  "language": "de",
  "ui_language": "en",
  "backend": "openai-whisper",
  "hotkey_mode": "hold",
  "transcription_hotkey": "KEY_LEFTALT",
  "openai_api_key_env": "OPENAI_API_KEY",
  "autopaste": true,
  "always_on_top": false,
  "paste_key_delay_ms": 80,
  "audio_device": "@DEFAULT_SOURCE@",
  "notes_folder": "~/Blitztext-Notizen",
  "history_size": 50,
  "llm_provider": "openai",
  "llm_base_url": "",
  "llm_model": "gpt-6-luna",
  "tts_provider": "piper",
  "tts_voice": "",
  "tts_speed": 1.0,
  "compose_signature_text": "",
  "compose_signature_auto_append": false,
  "compose_custom_preset_text": "",
  "workflows": {
    "text_improver_tone": "neutral",
    "writing_preset": "standard",
    "emoji_density": "mittel",
    "dampf_system_prompt": ""
  }
}
```

- **model**: Whisper model size (`tiny`, `base`, `small`, `medium`, `large`, `large-v2`, `large-v3`, `large-v3-turbo`). Default: `base`.
- **language**: Transcription language (`de`, `en`) or `auto`.
- **ui_language**: Language of the app interface (`de` or `en`). Default: `de`. Changes take effect after a restart.
- **backend**: `openai-whisper` or `faster-whisper` (local), or `openrouter` / `openai-cloud` (cloud transcription with `openai/gpt-transcribe` / `gpt-transcribe`). **Privacy:** with a cloud backend the recorded audio is sent to OpenRouter or OpenAI; the key is read from `OPENROUTER_API_KEY` / `OPENAI_API_KEY` (or your configured variable names), never stored in the config. The *Local* workflow always transcribes locally with `faster-whisper`, even if a cloud backend is configured.
- **hotkey_mode**:
  - `toggle`: press once to start, press again to stop.
  - `hold`: recording runs as long as the hotkey is held. Presses below 150 ms are discarded; empty recordings return to ready without a persistent error state.
- **transcription_hotkey**: Recording key captured by the global hotkey daemon. Default: `KEY_LEFTALT`.
- **openai_api_key_env**: Name of the environment variable for the API key. Default: `OPENAI_API_KEY`. For OpenRouter use `OPENROUTER_API_KEY`.
- **llm_provider**: `openai` (default), `openrouter`, or `custom`.
- **llm_base_url**: Custom API base URL. Empty = OpenAI default. For OpenRouter: `https://openrouter.ai/api/v1`.
- **llm_model**: Model name at the provider, e.g. `gpt-6-luna` (OpenAI) or `openai/gpt-6-luna` (OpenRouter).
- **autopaste**: Pastes via `ydotool`.
- **always_on_top**: Keeps the main window above other windows (default `false`). On Wayland the app then runs through XWayland, because native Wayland has no such protocol; takes effect after a restart.
- **paste_key_delay_ms**: Delay in milliseconds between synthetic key events for auto-paste. Default: `80`.
- **audio_device**: Name of the audio source.
- **notes_folder**: Folder for dictation notes; it must stay inside your home directory. Default: `~/Blitztext-Notizen`.
- **history_size**: Number of recent transcripts kept in the History window. Clamped to 10-100. Default: `50`.
- **compose_signature_text**: Signature text appended in the Compose window.
- **compose_signature_auto_append**: Auto-append signature after every generation in Compose (`true`/`false`).
- **compose_custom_preset_text**: Free-form system prompt for the "Custom preset…" option in the Compose window.
- **tts_provider**: Always `piper` (local). OpenAI cloud read-aloud was removed in v0.9.2; legacy `tts_openai_*` keys are ignored.
- **tts_voice**: Voice name used by the active TTS provider. Default: `""` = Piper default voice.
- **tts_speed**: Speech speed multiplier for "Read aloud". Default: `1.0`.
- **workflows**: Fine-tuning of tonality (`text_improver_tone`), text action (`writing_preset`), emojis (`emoji_density`), and the steam-release prompt (`dampf_system_prompt`).
</details>

---

## Secrets

API keys are never stored in `config.json` — they are read from environment variables at runtime.

**Recommended: `secrets.env`.** Place your key(s) in `~/.config/blitztext-linux/secrets.env`, one `NAME=VALUE` pair per line — the variable name matches the provider selected under **Settings → Text & AI → "API key environment"** (e.g. the OpenAI variable for OpenAI, the OpenRouter variable for OpenRouter), and `VALUE` is the secret key you got from that provider:

```bash
<VARIABLE_NAME>=<your-secret-value>
```

`./run.sh` and the systemd user service load this file automatically. `config.json` only stores the *name* of the environment variable to read (`openai_api_key_env`), never the key itself.

- Which variable is used depends on **Settings → Text & AI → "API key environment"** and the selected LLM provider (`OPENAI_API_KEY` for OpenAI, `OPENROUTER_API_KEY` for OpenRouter, or a custom name for a custom endpoint).
- Without a valid key, the LLM workflows (`Dictate & improve`, `Make it factual`, `Add emojis`) are disabled or fail with an error message; local transcription and Piper TTS keep working.
- Never commit `secrets.env`, API keys, or tokens to git. If a key is ever exposed (e.g. committed by accident or pasted into an issue), rotate it immediately with the provider.
- `config.json` is written with restrictive permissions (`0o600`); keep the same expectation for `secrets.env`.

---

## Tests

Install the test dependencies into the project venv and run the suite locally:

```bash
.venv/bin/pip install -r requirements-dev.txt
.venv/bin/python -m pytest tests/
```

With `WHISPER_GUI_TESTS=1 QT_QPA_PLATFORM=offscreen .venv/bin/python -m pytest tests/`, the GUI tests (main window, compose window) run additionally — this is the same invocation CI uses (Python 3.11, 3.12 and 3.14).

The recorder tests need `XDG_RUNTIME_DIR`. A normal desktop session sets it; in containers or minimal SSH sessions create one first, otherwise the tests fail with `XDG_RUNTIME_DIR ist nicht gesetzt`:

```bash
export XDG_RUNTIME_DIR="/tmp/runtime-$(id -u)" && mkdir -p -m 700 "$XDG_RUNTIME_DIR"
```

For a custom `XDG_RUNTIME_DIR`, no parent directory may be group- or world-writable (on Ubuntu the default umask 002 makes new folders 775), otherwise the recorder refuses to start with `Unsicheres Elternverzeichnis der Recorder-Runtime`. Create the parent with `mkdir -m 700`.

`QT_QPA_PLATFORM=offscreen` (or `minimal`) also works in a shell without `WAYLAND_DISPLAY`/`DISPLAY`, e.g. a plain SSH session. Because Blitztext is single-instance, a second launch only shows the running window and exits with 0; for a separate test instance point `XDG_RUNTIME_DIR` (and, to keep your real settings untouched, `XDG_CONFIG_HOME`) to a scratch directory.

Headless systems additionally need the Qt offscreen libraries: `sudo apt install libegl1 libgl1 libxkbcommon0 libdbus-1-3`.

`bash scripts/verify.sh` runs session-aware diagnostics for X11, Wayland, and clipboard backends — useful after installation or when troubleshooting hotkeys/paste behavior. Its output is diagnostic guidance, not a support promise; see the compatibility notes it prints for your desktop session.

---

## Flatpak MVP status

`packaging/flatpak/` contains an **experimental** Flatpak manifest spike — it is not a release channel and not published on Flathub.

- The manifest targets `org.kde.Platform`/`org.kde.Sdk` 6.10 (Python 3.13). The previous 6.8 runtime has been end-of-life upstream since 2025-12-02.
- A full local build against 6.10 succeeded; the app starts in the build sandbox (X11), and the test suite passes on Python 3.13.
- Inside the Flatpak sandbox, several features are intentionally disabled or degraded: no global hotkeys (no evdev/input-device access), no `ydotool` auto-paste (clipboard copy still works via the Qt fallback), no local Whisper transcription (excluded from `requirements-flatpak.txt` due to its size — cloud transcription/LLM workflows still work with `--share=network`), and no desktop notifications (`notify-send` is not bundled).
- No signing, no AppStream metadata, no `.desktop` file, and no packaged release exist for this spike.

See [`packaging/flatpak/README.md`](packaging/flatpak/README.md) for the exact manifest scope, build commands, and known deviations from Flathub conventions.

---

## Known limitations

- **Linux exclusive:** For Linux systems only.
- **Wayland focus:** Developed for Wayland (`wl-clipboard`, `ydotool`).
- **Privacy:** Local workflows stay 100% on your machine. OpenAI or OpenRouter is only contacted when needed for LLM or cloud transcription (`openrouter` / `openai-cloud` backend, which sends the recorded audio).
- **Security (`evdev` & `input` group):** The tool reads input globally via `/dev/input/event*`. At the system level, this means all of the user's processes could read along with input (a trade-off under Wayland without XDG GlobalShortcuts). Only use Blitztext in environments you trust!
- **Flatpak sandbox:** See [Flatpak MVP status](#flatpak-mvp-status) above — global hotkeys, auto-paste, local Whisper, and desktop notifications are unavailable inside the sandbox.

---

## Development

This project was designed with the support of artificial intelligence (AI-assisted). Architecture, code, and tests were reviewed manually and verified locally for function/security. See [CONTRIBUTING.md](CONTRIBUTING.md) for how to propose changes.

<details>
<summary><b>Directory overview</b></summary>

```text
.
├── app/
│   ├── __init__.py
│   ├── audio_recorder.py   # PulseAudio/PipeWire recording via parec
│   ├── blitztext_linux.py  # PyQt6 main application (system tray)
│   ├── compose_window.py   # Compose window for text-only AI rewriting
│   ├── config.py           # Configuration manager
│   ├── history_panel.py    # Transcript history panel
│   ├── hotkey_service.py   # evdev-based hotkey daemon
│   ├── i18n.py             # Interface translations (DE/EN)
│   ├── llm_service.py      # OpenAI / OpenRouter / custom endpoint interface
│   ├── main_window.py      # Main application window
│   ├── paste_service.py    # Wayland clipboard integration
│   ├── transcribe.py       # Whisper transcription
│   ├── tts_window.py       # Read Aloud window with player and audio export
│   ├── tts_cache.py        # Audio cache shared by read aloud and export
│   ├── tts_player.py       # Paragraph playback with seeking
│   ├── workflows.py        # Workflow definitions
│   └── writing_presets.py  # Text action definitions and legacy preset migration
├── docs/                   # Setup, privacy, read-aloud and release documentation
├── packaging/flatpak/      # Experimental Flatpak MVP spike (see above)
├── tests/                  # Test suite
└── README.md               # This document (German version: README.de.md)
```
</details>

---

## Legal / Imprint & privacy (original project)

This project is a Linux port of the macOS application "Blitztext". For fairness and correct attribution, we refer to the legal information of the original project:

The original project is an experimental, non-commercial open-source project under the MIT license. The associated website ([blitztext.de](https://blitztext.de/)) is operated by Blackboat Internet GmbH:

- Imprint: https://www.blackboat.com/impressum
- Privacy: https://www.blackboat.com/datenschutz

---

<div align="center">
  <sub>Made with ❤️ (and a little AI help).</sub>
</div>

### Release notes (v0.9.4): Help and audio import

- A question-mark button in the main window opens a short overview of the functions, your record key and the shortcuts.
- The read-aloud window can import audio files, with a button or by drag and drop, and turn them into text locally.

### Release notes (v0.9.3): Transcription fix

- Local transcription works again: the installer and the update archive pin `av<19`, because PyAV 19 broke faster-whisper. Updating through *Settings → Updates* rebuilds the environment with the pin.

### Release notes (v0.9.2): Model refresh

- OpenAI retires `gpt-4o-mini` (2027-01-14) and `gpt-4o-transcribe` (2027-02-26): the defaults are now `gpt-6-luna` and `gpt-transcribe`, saved choices are migrated, and Whisper models show size and usage.
- New since v0.9.1:

- New: prompt generator, copy-only agent start, dictation collections, commands menu and settings export/import; only one instance runs per user. See [CHANGELOG.md](CHANGELOG.md).
- The main window keeps the selected *With AI* mode after a recording instead of falling back.
- GUI recordings in *Local* mode never use a configured cloud transcription backend.
- Switching between OpenAI and OpenRouter remembers the last model per provider; stale recorder errors are cleared after stopping.
- Compose window: *Insert* closes the window before pasting, which fixes a deadlock and focus freeze.

### Release notes (v0.9.1): Discard, updater and cloud transcription

A running recording can now be cancelled with **Discard** (main window and tray menu): the temporary audio is deleted and nothing is transcribed. Settings → Updates checks for new public GitHub releases and installs them without Git or a token. <kbd>Esc</kbd> closes the history window and the dictation popup. Cloud transcription backends `openrouter` and `openai-cloud` are available in the settings; see the privacy note under `backend`.

### Release notes (v0.9.0): Local | With AI switch and safer recording

The main window has a visible Local | With AI switch, quick switches for the AI provider and the Whisper model, and a small settings gear. Dictated text is cleaned locally (term joining, replacements, fillers, stutters) before pasting or rewriting.

AI recordings without a usable key are refused before the audio starts, from the button and from hotkeys alike. Compose voice routing keeps working without a key. Personal key variable names (names only, never key values) survive provider switches and restarts, and a failed config save no longer leaves a temp file behind.

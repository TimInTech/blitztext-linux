# Command snippets and settings transfer

## Copy a saved command

Open **Commands** with the terminal button in the main window or from the tray.
Select a title to copy its command to the clipboard. Blitztext never runs or
pastes it. Review multi-line commands before pasting them into a shell.

Both menus reload the Markdown file when opened. With a vault folder configured,
Blitztext looks for `60_Notizen/CLI-Tools/Blitztext-Befehle.md` there. If there
is no vault file, it uses `~/.config/blitztext-linux/snippets.md`. It creates
this local file with examples on first use (mode `0600`) and never overwrites it.

Use an optional `## Group` and a `### Title` for each snippet. Only the first
fenced code block under a title counts. The clipboard preserves internal line
breaks and omits the final newline.

````markdown
## Git

### Recent commits

```bash
git log --oneline -n 10
```
````

The menu counts broken blocks and entries with suspected secrets separately.
Checks cover the group, title and command. Control characters and unclosed
blocks can make a command unsafe to paste. The secret filter can hide a harmless
commit hash or miss an unusual password. Keep secrets out of the file and use
environment references such as `$MY_TOKEN`.

## Take settings to another computer

1. Save pending edits. In **Settings → General**, select **Export…**. The
   suggested location is `60_Notizen/Blitztext/` inside the configured vault,
   otherwise `~/Blitztext-Notizen/`. Keep the JSON private, especially in
   synced folders. It can contain signatures, prompts, terms and personal paths.
2. On the other computer, choose **Import…** and select the JSON file. Review
   **Old → New**, skipped fields, agent permissions and environment variables.
   Cancel leaves your configuration untouched.
3. Check the provider, endpoint, variable names, models and transcription
   backend. Enable the separate checkbox only if you trust the entire connection
   group. Cloud backends can receive audio. A new endpoint can receive text and
   the key from a local variable. Without confirmation the entire group stays
   unchanged, including the Whisper model.
4. Choose **Apply**. This closes Settings and discards any unsaved form edits.
   The new hotkey and interface language take effect immediately. The next
   dictation uses the selected language, model and backend. Check the microphone,
   voice, folders, replacement rules and agent workspaces on the destination.

### What travels

- The private JSON file (mode `0600`, maximum 1 MiB) carries settings, version
  information, export time and an `omitted` list of field names. Home paths
  use `~/` and expand on the destination.
- Only environment variable **names** travel for API keys. Set their values
  locally on each computer. A JSON `null` for `tts_openai_api_key_env` means
  the name follows the provider. A missing or rejected connection field keeps
  the whole group local, including when reading older exports.
- Agent environments retain only path values with safe-looking names. Checks
  for secrets in free text are heuristic. Review the file before sharing it.
- Cloud TTS consent and the active collection stay local. The transfer excludes
  API key values, `secrets.env`, history, audio, notes, collections, command
  files, installed voices and model files.

### Recovery

Before a change, Blitztext saves the previous configuration next to
`~/.config/blitztext-linux/config.json` as `config.json.bak-<timestamp>`
(mode `0600`). This local backup can contain legacy secrets. Keep it private.
To restore it, quit Blitztext, copy the chosen backup back to `config.json`
with mode `0600` and start Blitztext again.

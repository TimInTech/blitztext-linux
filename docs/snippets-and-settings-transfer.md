# Command snippets and settings transfer

## Command snippets

Saved console commands are read from one Markdown file and offered for copying
in the tray submenu "Befehle" (commands).

| Setup | File |
|---|---|
| Without Obsidian | `~/.config/blitztext-linux/snippets.md`, created with a small example on first use and never overwritten |
| Obsidian vault | `60_Notizen/CLI-Tools/Blitztext-Befehle.md` inside the vault |

Format: `## Group` is optional, each `### Title` needs a fenced code block
below it.

````markdown
## Git

### Recent commits

```bash
git log --oneline -n 10
```
````

Only the first code block below a title counts. Multi-line commands stay as
they are; no trailing newline is copied.

### Hidden snippets

Snippets whose command, title or group looks like it contains a key or password
are not shown. This is a heuristic, not a guarantee:

- It can hide harmless commands, for example ones with a full 40-character
  commit hash. Use a short hash instead.
- It can miss secrets, for example short passwords passed as `-p...`.

Do not store secrets in the snippet file. Refer to environment variables
instead (`$MY_TOKEN`).

## Settings transfer

Export writes a JSON file (mode `0600`) with the schema version, app version,
export time and the Blitztext settings. Import it on the other machine.

- **No key values.** Only names of environment variables (`*_env`) travel. Set
  the variables or `secrets.env` on the target machine yourself.
- **Not included:** API keys, `secrets.env`, history, notes, collections, the
  snippet file, voices and models.
- Unknown, secret or invalid entries are skipped and reported; the existing
  value stays.
- Please check after importing: notes folder, audio device, voice, LLM base
  URL, collection and vault folders, agent workspaces and agent profiles.

The export contains personal settings such as folder paths, signature text and
custom terms. Import only files you created yourself: a settings file decides
which server receives your dictated text and which key variable is used.

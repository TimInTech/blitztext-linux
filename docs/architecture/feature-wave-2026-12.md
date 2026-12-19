# Architecture decision: feature wave 2026-12

Status: accepted for implementation (2026-12-19). Scope: prompt generator, named
collections with an in-app editor, agent start ("copy command"), command
snippets, settings export/import, WhatsApp audio polish. Out of scope: Flatpak
(`packaging/flatpak/` stays unchanged), DeepSeek Harness as a prompt target.

## Why this document exists

Several agents work in parallel (two Claude Code sessions on a second machine,
Codex sessions, the coordinating session). Each package owns its own files. The
interfaces below are fixed so that packages can be written independently and
wired together later without renegotiation. Changing a signature here needs a
note in the pull request that does it.

## Rules for every package

- One branch per package, based on the integration branch `integration/feature-wave-2026-12` (later `main`).
- New logic lives in **Qt-free modules** under `app/` with tests under `tests/`.
  Qt-free means: no `PyQt6` import at module level or inside functions.
- `app/main_window.py` and `app/blitztext_linux.py` are touched only by the UI
  packages (P2, S2, A2) and by the wiring step, one package at a time.
- New settings live only in the `features` block of `DEFAULTS` in
  `app/config.py` and are read through `app/feature_settings.py`. No other
  edits to `app/config.py`.
- UI strings go through `app/i18n.py` (German and English).
- Tests are written with the package but **run once, in the bundled check at the
  end of the wave**, not after each edit (see `AGENTS.md`).
- Never commit keys, audio, transcripts or personal paths.

## Module map

| Module | Package | Qt | Purpose |
|---|---|---|---|
| `app/feature_settings.py` | ADR (done) | no | Typed, validated view of `config.features` |
| `app/prompt_targets.py` | R1+P1 | no | Prompt profiles per target agent (data) |
| `app/prompt_builder.py` | R1+P1 | no | Builds system prompt and user message for one LLM call |
| `app/note_collections.py` | S1 | no | Named collections, append, read/write, Obsidian link |
| `app/snippets.py` | SN+CF | no | Command snippets from a Markdown file |
| `app/settings_transfer.py` | SN+CF | no | Export/import of settings without secrets |
| `app/agent_launch.py` | A1 | no | Builds the agent CLI command line (copy only) |
| `app/audio_import.py` (extend) | W1 | no | WhatsApp file name ordering |
| `app/tts_window.py` (extend) | W1 | yes | WhatsApp export preset |

The collections module is named `note_collections` on purpose: an
`app/collections.py` would shadow the standard library `collections` module
when `app/blitztext_linux.py` is started directly (its directory is
`sys.path[0]`).

## Interfaces

Signatures are binding; bodies are stubs until the package lands.

### `app/prompt_targets.py`

```python
@dataclass(frozen=True)
class PromptTarget:
    key: str                 # "generic", "claude_code", "codex", "antigravity", "gemini", "hermes"
    label: str               # display name, not translated (product names)
    guidance: str            # short English instructions appended to the system prompt
    max_words: int           # soft length budget for the generated prompt
    sources: tuple[str, ...] # URLs of the official guides the guidance is based on

TARGETS: Mapping[str, PromptTarget]
DEFAULT_TARGET_KEY = "generic"
def get_target(key: str) -> PromptTarget  # unknown key -> generic
```

### `app/prompt_builder.py`

```python
class PromptMode(str, Enum):
    IMPROVE = "improve"   # clearer, more complete, well structured; same scope
    SHORTEN = "shorten"   # remove repetition and filler
    OPEN = "open"         # goal, acceptance, stated context/constraints; prescribes no files/libraries/architecture

@dataclass(frozen=True)
class PromptOptions:
    target: str = "generic"
    modes: frozenset[PromptMode] = frozenset({PromptMode.IMPROVE})
    deepen: bool = False          # four "deeper, not bigger" questions; answers become requirements
    bundle_checks: bool = True    # adds six fixed working rules (one bundled check at the end)
    language: str = "de"          # language of the generated prompt
    custom_terms: tuple[str, ...] = ()  # names and terms to spell exactly like this
    explain: bool = False         # with deepen: print the four answers before the prompt

RESULT_SEPARATOR = "<<<PROMPT>>>"

def build_system_prompt(options: PromptOptions) -> str
def build_user_message(raw_text: str, options: PromptOptions) -> str
def split_result(text: str) -> tuple[str, str]  # (analysis, prompt); no separator line -> ("", text)
```

The UI sends both strings with the existing `LLMService.rewrite_raw(system_prompt,
user_message)`: exactly one LLM call per generated prompt.

`language` has no field in `FeatureSettings`: the UI passes its interface
language. `custom_terms` are listed in the system prompt as correct spellings.
The user message is the dictation inside `<dictation>…</dictation>`, with an
embedded end tag or result separator defused; blank input stays blank.

`deepen` follows Felix Rieseberg's method (see `docs/prompt-targets.md`): the model
answers four questions and adds the answers as requirements in a last section headed
"Vertiefung (vorgeschlagen, nicht vom Nutzer)" / "Deepening (suggested, not from the
user)". The scope must not grow. `explain` shows these answers, so it has no effect
without `deepen`. The UI passes the model's answer through `split_result`, shows both
parts and copies only the prompt. An empty prompt part means the answer was cut off:
report it, never copy the analysis instead. Like `language`, `explain` has no field in
`FeatureSettings`.

The lines added by `bundle_checks` are fixed text in the prompt language and apply
whatever the mode or target says. The system prompt stays within 5000 characters,
not counting `custom_terms`.

### `app/note_collections.py`

```python
DEFAULT_COLLECTION = "Diktat"

@dataclass(frozen=True)
class Collection:
    name: str
    path: Path

class CollectionConflict(RuntimeError):         # raised by write(..., expected=...)
    name: str
    current: str                                # text in the file right now

class CollectionStore:
    def __init__(self, root: Path, *, vault: bool = False) -> None
    def list(self) -> list[Collection]          # sorted by name, case-insensitive
    def get_or_create(self, name: str) -> Collection
    def rename(self, old: str, new: str) -> Collection
    def append(self, name: str, text: str, *, when: datetime | None = None) -> Path
    def read(self, name: str) -> str
    def write(self, name: str, text: str, *, expected: str | None = None) -> None  # editor save, atomic
    def obsidian_uri(self, name: str) -> str | None # "obsidian://open?path=..." in vault mode, else None

def sanitize_name(name: str) -> str              # file-system safe, never leaves root
def store_from_settings(settings: FeatureSettings) -> CollectionStore
```

File format: one Markdown file per collection, `<name>.md`. Each append adds a
block `## <ISO timestamp>` followed by the text. In vault mode a new file starts
with front matter (`tags: [blitztext, sammlung]`, `erstellt: <date>`,
`herkunft: eigen`). Local root default `~/Blitztext-Notizen/Sammlungen/`; vault
root is `<collections_vault_dir>/<collections_vault_subdir>` (default subdir
`60_Notizen/Blitztext`).

Editor save: the editor passes the text it got from `read` (or stored with its
last `write`) as `expected`, not text read back from the widget, which may have
changed line endings. The store compares it with the file under the same lock
that `append` uses. If they differ, nothing is written and `CollectionConflict`
is raised with the current text in `current`. A missing file counts as empty.
Without `expected` the file is replaced unconditionally. The lock covers
Blitztext only, not Obsidian or a sync tool.

Folders: in vault mode `collections_vault_dir` must already exist, otherwise
`store_from_settings` raises `FileNotFoundError`; its store does the same if the
folder disappears later. Only the subdirectory is created. The local folder is
created when missing. Folders outside the home directory are allowed.

### `app/snippets.py`

```python
@dataclass(frozen=True)
class Snippet:
    title: str
    command: str
    group: str = ""

def parse_snippets(markdown: str) -> list[Snippet]
def load_snippets(path: Path) -> list[Snippet]        # missing file -> []
def default_local_path() -> Path                      # ~/.config/blitztext-linux/snippets.md
def ensure_local_default(path: Path) -> Path          # writes a small example file once, 0600
def looks_secret(command: str) -> bool                # filtered out of the menu
```

Markdown format: `## Group` headings optional, `### Title` per snippet, the first
fenced code block below it is the command.

### `app/settings_transfer.py`

```python
SCHEMA_VERSION = 1

def export_settings(config: BlitztextConfig) -> dict[str, Any]   # no secret values
def write_export(data: dict[str, Any], path: Path) -> None       # JSON, 0600
def read_import(path: Path) -> dict[str, Any]                    # validates schema_version
def apply_import(config: BlitztextConfig, data: dict[str, Any]) -> list[str]  # returns skipped keys
```

Export contains `schema_version`, `app_version` and the config, without
`openai_api_key` and without any key whose name ends in `_key`, `_token`,
`_secret` or `_password` unless it ends in `_env` (those hold variable names, not
values). Import never writes secrets and ignores unknown keys.

### `app/agent_launch.py`

```python
class AgentCli(str, Enum):
    CLAUDE = "claude"
    CODEX = "codex"
    ANTIGRAVITY = "agy"
    GEMINI = "gemini"
    HERMES = "hermes"

@dataclass(frozen=True)
class Workspace:
    main_dir: Path
    extra_dirs: tuple[Path, ...] = ()

@dataclass(frozen=True)
class LaunchProfile:
    name: str
    cli: AgentCli
    model: str | None = None
    effort: str | None = None
    autonomous: bool = False      # maps to the CLI's "skip permissions" flag
    plan_mode: bool = False
    env: Mapping[str, str] = field(default_factory=dict)  # e.g. CODEX_HOME

def build_argv(profile: LaunchProfile, workspace: Workspace, prompt: str | None) -> list[str]
def to_shell_line(argv: Sequence[str], *, cwd: Path, env: Mapping[str, str]) -> str
```

`to_shell_line` returns one line for the clipboard (`cd -- DIR && VAR=value cmd
args...`), every part quoted with `shlex.quote`. Flags are only those present in
the captured `--help` output of **both** machines (`tests/fixtures/cli-help/`).

Accepted exception: the Codex effort level is set with
`--config model_reasoning_effort=<low|medium|high>`. `--config` is in both help
texts (deprecated on z2), but the key appears only in the z2 help of
`codex exec` and in the official configuration reference. Codex has no dedicated
effort flag; `docs/agent-launch.md` records the evidence and limits.

`plan_mode` maps to `--sandbox read-only` for Codex, which has no planning flag.
`capabilities(cli).plan_kind` is then `"read-only"`, and the UI must label it that
way. Codex extra directories are writable, so combining them with `plan_mode`
raises `ValueError`.

`main_dir` / `cwd` must be absolute after `~` expansion. Environment variables
that can load other code are rejected; names aimed at approvals or hooks need
`autonomous=True`. The UI shows all remaining variables next to the line.

### `app/feature_settings.py`

Implemented in this branch. `FeatureSettings.from_config(config)` returns a
frozen, validated view; `FeatureSettings` fields mirror the `features` block.

## Acceptance criteria (user view)

- **Prompt generator:** I dictate a task, pick a target and get a prompt I can
  paste, in at most three clicks after the recording. The prompt states goal,
  context, constraints and acceptance, but no file names or libraries unless I
  said them. With "deepen" the prompt also asks for better starting material,
  methods and independent evidence, in a marked section at the end and without a
  larger scope. If I ask for it, I see the analysis too; only the prompt is copied.
- **Collections:** I pick "Blitztext" once; every following dictation lands at
  the end of that file until I switch. Switching takes at most two clicks. I can
  open the collection in Blitztext, edit it, turn it into a prompt, a clean
  letter or a summary, and (vault mode) open it in Obsidian.
- **Agent start:** I choose agent, repository and options and get one command
  line in the clipboard that the CLI accepts as is. Nothing starts by itself.
  Autonomous mode is off by default and visibly marked when on.
- **Snippets:** My saved commands appear in a tray submenu; one click copies.
  Without Obsidian a local default file is created and used.
- **Settings transfer:** Export on one machine, import on another, and the app
  behaves the same, without any key leaving the machine.
- **WhatsApp:** Several voice messages, dropped or picked, come back as one text
  in the right order without AI. Read-aloud export offers "WhatsApp voice note".

## Risk review

| Risk | Where | Control |
|---|---|---|
| Shell injection via prompt, path or model text | `agent_launch` | argv list, `shlex.quote` per part, tests with `$()`, backticks, quotes, newlines, leading `-` |
| Instructions inside dictated or foreign text (voice messages, collections) | `prompt_builder`, P2 | delimiter and examples (no guarantee); the UI always shows the prompt before copying and never hands it to an agent directly |
| Autonomous agent started from voice | A2 | copy only, never execute; autonomous flag needs its own switch, default off |
| Keys in export | `settings_transfer` | allow-list by name rule, test with legacy `openai_api_key` |
| Keys shown in snippet menu | `snippets` | `looks_secret` filter, test with typical key shapes |
| Path traversal via collection name | `note_collections` | `sanitize_name`, resolved path must stay below root |
| Lost dictation on concurrent append | `note_collections` | append with `O_APPEND` and one `write` per block; editor save atomic via temp file + `os.replace` |
| Vault sync conflicts | vault mode | documented; one block per append keeps conflicts small |
| Stale CLI flags | `agent_launch` | fixtures from both machines, tests fail if a flag, effort level or plan value is missing from a fixture (Codex effort: see the exception above) |

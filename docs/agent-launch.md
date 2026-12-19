# Interaktive Agenten im Terminal starten

Blitztext erstellt einen Befehl zum Kopieren. Erst wenn du ihn im Terminal
einfügst und bestätigst, wechselt die Shell ins Haupt-Repository und startet
den Agenten. Schlägt der Verzeichniswechsel fehl, verhindert `&&` den Start.
Prüfe vor dem Einfügen besonders die Ordner und die Rechte.

## Belegte Optionen

Die Zeilennummern beziehen sich jeweils auf **z2 / t14** in
[`tests/fixtures/cli-help/`](../tests/fixtures/cli-help/). Die
[Versionen vom 19.12.2026](../tests/fixtures/cli-help/VERSIONS.md) bestimmen
die gemeinsame Auswahl. Hermes ist nur auf z2 installiert.

| CLI und Hilfetext | Interaktiver Startprompt | Zusatzordner | Modell und Denkstufe | Planung | Alle Rechte |
|---|---|---|---|---|---|
| Claude Code [z2](../tests/fixtures/cli-help/z2/claude.txt) / [t14](../tests/fixtures/cli-help/t14/claude.txt) | positional (1–7 / 1–7) | `--add-dir` für alle Ordner (10 / 10) | `--model` (138 / 138), `--effort` (89–90 / 89–90) | `--permission-mode plan` (154–157 / 154–157) | `--dangerously-skip-permissions` (74 / 74) |
| Codex [z2](../tests/fixtures/cli-help/z2/codex.txt) / [t14](../tests/fixtures/cli-help/t14/codex.txt) | positional (3–5, 38–39 / 3–5, 41–42) | `--add-dir` je Ordner (113 / 110) | `--model` (76 / 75) | – | `--dangerously-bypass-approvals-and-sandbox` (99 / 96) |
| Antigravity [z2](../tests/fixtures/cli-help/z2/agy.txt) / [t14](../tests/fixtures/cli-help/t14/agy.txt) | `--prompt-interactive` (26 / 23) | `--add-dir` je Ordner (2 / 2) | `--model` (17 / 15), `--effort` (9 / 9) | `--mode plan` (16 / 14) | `--dangerously-skip-permissions` (7 / 7) |
| Gemini CLI [z2](../tests/fixtures/cli-help/z2/gemini.txt) / [t14](../tests/fixtures/cli-help/t14/gemini.txt) | `--prompt-interactive` (20 / 21) | `--include-directories` je Ordner (39 / 41) | `--model` (18 / 19) | `--approval-mode plan` (25 / 26) | `--yolo` (24 / 25) |
| Hermes [nur z2](../tests/fixtures/cli-help/z2/hermes.txt) | `--tui` ohne Startprompt (171, 183) | – | `--model` (121–124), `--reasoning` (130–134) | – | `--yolo` (158–159) |

**„Alle Rechte“ ist standardmäßig aus.** Nur `autonomous=True` setzt das
entsprechende Flag. Es kann Bestätigungen umgehen und bei Codex auch die
Sandbox abschalten. Die lokale Konfiguration des Agenten gilt weiterhin.
Blitztext lässt Planung und autonome Ausführung nur einzeln zu.

- Claude und Antigravity bieten `low`, `medium`, `high`, `xhigh`, `max`.
  Antigravity nennt `none` nur auf z2. Hermes bietet zusätzlich zu den fünf
  gemeinsamen Stufen `none`, `minimal` und `ultra`.
- Codex und Gemini haben keine gemeinsam belegte Option für die Denkstufe.
  Der Codex-Schlüssel `model_reasoning_effort` steht nur im z2-Hilfetext
  für [`exec --remote`](../tests/fixtures/cli-help/z2/codex-exec.txt#L49-L52).
- Hermes unterstützt laut vorliegender Hilfe keine Übergabe eines Prompts
  beim interaktiven Start. `chat -q` ist eine Einzelabfrage (182),
  `--oneshot` umgeht Freigaben (110–115). Gib den Prompt in der TUI ein.
  `--in` wechselt das Arbeitsverzeichnis (143–146), fügt aber keinen Ordner hinzu.
- Gemini trennt Zusatzordner auch an Kommas. Blitztext weist solche Pfade
  zurück, damit nur die gewählten Ordner freigegeben werden.

## Beispielzeilen

Die Beispiele setzen passende lokale Verzeichnisse, installierte CLIs und
Zugriff auf die gewählten Modelle voraus. Jede Zeile ist ein eigener Befehl.

```bash
cd -- '/srv/Mein Projekt' && claude --model=sonnet --effort high --permission-mode plan --add-dir /srv/Wissen /srv/Doku -- 'Plane die Umstellung.'
cd -- /srv/repo && CODEX_HOME='/srv/Codex Profil' codex --add-dir /srv/Wissen -- 'Prüfe die Änderungen.'
cd -- /srv/repo && agy --effort medium --mode plan '--prompt-interactive=Entwirf einen Testplan.'
cd -- /srv/repo && gemini --include-directories /srv/Wissen '--prompt-interactive=- Prüfe die Doku.'
cd -- /srv/repo && hermes --tui --reasoning high
```

## Einbindung und Eingabeformat

```python
options = capabilities(profile.cli)
argv = build_argv(profile, workspace, prompt)
line = to_shell_line(argv, cwd=workspace.main_dir, env=profile.env)
```

Die Oberfläche kann `options.prompt`, `options.extra_dirs`, `options.plan_mode`
und `options.effort_levels` abfragen. Modell und autonome Ausführung gibt es
für alle fünf CLIs. `None` oder ein leerer Prompt startet ohne Vorgabe.
Bei nicht unterstützten Optionen wirft `build_argv` einen `ValueError`.

`profile_from_dict` und `workspace_from_dict` lesen je einen Eintrag aus
`FeatureSettings.agent_profiles` bzw. `FeatureSettings.agent_workspaces`.
Ungültige Einträge liefern `None` und werden als Ganzes übersprungen.
Die Felder entsprechen den [Datentypen der Architektur](architecture/feature-wave-2026-12.md).

```json
{
  "agent_profiles": [
    {"name": "Review", "cli": "codex", "env": {"CODEX_HOME": "/srv/Codex Profil"}},
    {"name": "Plan", "cli": "agy", "effort": "medium", "plan_mode": true}
  ],
  "agent_workspaces": [
    {"main_dir": "/srv/repo", "extra_dirs": ["/srv/Wissen"]}
  ]
}
```

Das Profil braucht `name` und `cli` (`claude`, `codex`, `agy`, `gemini` oder
`hermes`). Optional sind `model`, `effort`, die booleschen Schalter
`autonomous` und `plan_mode` sowie `env`. Variablennamen müssen
`[A-Za-z_][A-Za-z0-9_]*` entsprechen. Werte sind wörtliche Zeichenketten.
Nur vertrauenswürdige Profile und keine Geheimnisse verwenden. Die Zeile
kann in Zwischenablage, Prozessliste und Shell-Verlauf sichtbar sein.

Für `main_dir` und die optionale Liste `extra_dirs` am besten absolute Pfade
verwenden. Relative Zusatzordner beziehen sich auf das Haupt-Repository.
Blitztext prüft weder die Existenz der Ordner noch die Modellverfügbarkeit.

Die Ausgabe ist ein Shell-Befehl für Bash. `shlex.quote` schützt jedes
Argument und jeden Umgebungswert. Zeilenumbrüche bleiben innerhalb des
zitierten Prompts erhalten, sodass sich ein Befehl über mehrere sichtbare
Zeilen erstrecken kann. Bei Claude und Codex beendet `--` die Optionen
und bei Claude auch die Liste der Zusatzordner. Antigravity und Gemini
binden den Prompt mit `=` direkt an die Option. Relative Pfade mit führendem
Minus erhalten `./`, auch beim Sonderfall `cd -- ./-`.

# Interaktive Agenten im Terminal starten

Blitztext erstellt einen Befehl zum Kopieren. Erst wenn du ihn im Terminal
einfügst und bestätigst, wechselt die Shell ins Haupt-Repository und startet
den Agenten. Schlägt der Verzeichniswechsel fehl, verhindert `&&` den Start.
Prüfe vor dem Einfügen besonders die Ordner, die Umgebungsvariablen und die
Rechte.

## Bedienung

1. Öffne **Einstellungen → Agenten**. Lege einen Arbeitsbereich und ein
   Profil an. Trage Zusatzordner und Umgebungsvariablen jeweils zeilenweise
   ein, etwa `CODEX_HOME=~/arbeit`. Verwende keine Zugangsdaten. Klicke pro
   Eintrag auf **Übernehmen** und zum Schluss auf **Speichern**.
2. Wähle **Agent starten** im Tray oder im Stilmenü des Textverbesserers.
   Im Hauptfenster funktioniert auch **Strg+Umschalt+A**. Wähle Arbeitsbereich
   und Profil. Du kannst den vorgeschlagenen Prompt ändern oder leeren.
3. Prüfe den vollständigen Befehl, die Variablen und die Rechte.
   Zusatzordner kannst du für diesen Start abwählen. Bei **Nur lesen** mit
   Codex und bei Hermes bleiben sie automatisch ausgeschlossen. Der
   gespeicherte Arbeitsbereich bleibt erhalten.
4. Klicke auf **Befehl kopieren** und füge den Befehl im Terminal ein.
   Bei Hermes kannst du danach **Prompt kopieren** und den Text in die
   laufende Sitzung einfügen.

## Belegte Optionen

Die Zeilennummern beziehen sich jeweils auf **z2 / t14** in
[`tests/fixtures/cli-help/`](../tests/fixtures/cli-help/). Die
[Versionen vom 19.12.2026](../tests/fixtures/cli-help/VERSIONS.md) bestimmen
die gemeinsame Auswahl. Hermes ist nur auf z2 installiert.

| CLI und Hilfetext | Interaktiver Startprompt | Zusatzordner | Modell und Denkstufe | Planung oder nur Lesen | Alle Rechte |
|---|---|---|---|---|---|
| Claude Code [z2](../tests/fixtures/cli-help/z2/claude.txt) / [t14](../tests/fixtures/cli-help/t14/claude.txt) | positional (1–7 / 1–7) | `--add-dir` für alle Ordner (10 / 10) | `--model` (138 / 138), `--effort` (89–90 / 89–90) | `--permission-mode plan` (154–157 / 154–157) | `--dangerously-skip-permissions` (74 / 74) |
| Codex [z2](../tests/fixtures/cli-help/z2/codex.txt) / [t14](../tests/fixtures/cli-help/t14/codex.txt) | positional (3–5, 38–39 / 3–5, 41–42) | `--add-dir` je Ordner, **beschreibbar** (113–114 / 110–111) | `--model` (76 / 75), `--config` (42–46 / 45–51), siehe [Ausnahme](#ausnahme-denkstufe-bei-codex) | nur Lesen: `--sandbox read-only` (89–92 / 88–91) | `--dangerously-bypass-approvals-and-sandbox` (99 / 96) |
| Antigravity [z2](../tests/fixtures/cli-help/z2/agy.txt) / [t14](../tests/fixtures/cli-help/t14/agy.txt) | `--prompt-interactive` (26 / 23) | `--add-dir` je Ordner (2 / 2) | `--model` (17 / 15), `--effort` (9 / 9) | `--mode plan` (16 / 14) | `--dangerously-skip-permissions` (7 / 7) |
| Gemini CLI [z2](../tests/fixtures/cli-help/z2/gemini.txt) / [t14](../tests/fixtures/cli-help/t14/gemini.txt) | `--prompt-interactive` (20 / 21) | `--include-directories` je Ordner (39 / 41) | `--model` (18 / 19) | `--approval-mode plan` (25 / 26) | `--yolo` (24 / 25) |
| Hermes [nur z2](../tests/fixtures/cli-help/z2/hermes.txt) | `--tui` ohne Startprompt (171, 183) | – | `--model` (121–124), `--reasoning` (130–134) | – | `--yolo` (158–159) |

**„Alle Rechte“ ist standardmäßig aus.** Nur `autonomous=True` setzt das
entsprechende Flag. Es kann Bestätigungen umgehen und bei Codex auch die
Sandbox abschalten. Die lokale Konfiguration des Agenten gilt weiterhin.
Blitztext lässt Planung und autonome Ausführung nur einzeln zu.

- Claude und Antigravity bieten `low`, `medium`, `high`, `xhigh`, `max`.
  Antigravity nennt `none` nur auf z2. Hermes bietet zusätzlich zu den fünf
  gemeinsamen Stufen `none`, `minimal` und `ultra`. Gemini hat keine belegte
  Option für die Denkstufe.
- **Codex: nur Lesen statt Planung.** Ein Flag für die Planung steht in
  keinem der beiden Hilfetexte. `plan_mode=True` ergibt bei Codex deshalb
  `--sandbox read-only`. Das beschränkt laut Hilfe die vom Modell erzeugten
  Shell-Befehle, ändert aber nicht die Arbeitsweise.
- **Codex: Zusatzordner sind beschreibbar.** Wer eine Wissensbasis nur zum
  Nachlesen hinzufügt, gibt sie zum Schreiben frei. Mit dem Nur-Lesen-Modus
  passt das nicht zusammen; `build_argv` wirft dann einen `ValueError`.
  Dasselbe kann auftreten, wenn die eigene `config.toml` bereits
  `sandbox_mode = "read-only"` setzt. Das sieht Blitztext nicht.
- Hermes unterstützt laut vorliegender Hilfe keine Übergabe eines Prompts
  beim interaktiven Start. `chat -q` ist eine Einzelabfrage (182),
  `--oneshot` umgeht Freigaben (110–115). Gib den Prompt in der TUI ein.
  `--in` wechselt das Arbeitsverzeichnis (143–146), fügt aber keinen Ordner hinzu.
- Gemini trennt Zusatzordner auch an Kommas. Blitztext weist solche Pfade
  zurück, damit nur die gewählten Ordner freigegeben werden.

### Ausnahme: Denkstufe bei Codex

Sonst gilt: Blitztext nutzt nur, was in **beiden** Hilfetexten steht. Für die
Denkstufe von Codex gibt es dort kein eigenes Flag. Blitztext setzt sie mit
`--config model_reasoning_effort=<stufe>`:

- `--config` ist auf beiden Rechnern belegt, auf z2 allerdings als
  „Deprecated“ (42–46 / 45–51).
- Den Schlüssel nennt nur z2, und zwar bei
  [`exec --remote`](../tests/fixtures/cli-help/z2/codex-exec.txt#L49-L52).
  Für t14 stützt er sich auf die
  [Konfigurationsreferenz](https://learn.chatgpt.com/docs/config-file/config-reference).
- Angeboten werden nur `low`, `medium` und `high`. Welche Stufen wirken,
  hängt laut Referenz von Modell und Client ab.

Entfällt `--config` in einer neu erfassten Hilfe, schlägt der Flag-Test fehl.

## Beispielzeilen

Die Beispiele setzen passende lokale Verzeichnisse, installierte CLIs und
Zugriff auf die gewählten Modelle voraus. Jede Zeile ist ein eigener Befehl.

```bash
cd -- '/srv/Mein Projekt' && claude --model=sonnet --effort high --permission-mode plan --add-dir /srv/Wissen /srv/Doku -- 'Plane die Umstellung.'
cd -- /srv/repo && CODEX_HOME='/srv/Codex Profil' codex --config model_reasoning_effort=high --add-dir /srv/Wissen -- 'Prüfe die Änderungen.'
cd -- /srv/repo && codex --sandbox read-only -- 'Erkläre den Aufbau.'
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
und `options.effort_levels` abfragen. `options.plan_kind` liefert `"plan"`
oder bei Codex `"read-only"`; die Oberfläche soll dort „Nur lesen“ statt
„Planung“ anzeigen. `options.extra_dirs_writable` ist `True`, wenn die Hilfe
Schreibzugriff nennt. `False` heißt nicht, dass die Ordner geschützt sind.
Modell und autonome Ausführung gibt es für alle fünf CLIs. `None` oder ein
leerer Prompt startet ohne Vorgabe. Bei nicht unterstützten Optionen wirft
`build_argv` einen `ValueError`.

`profile_from_dict` und `workspace_from_dict` lesen je einen Eintrag aus
`FeatureSettings.agent_profiles` bzw. `FeatureSettings.agent_workspaces`.
Ungültige Einträge liefern `None` und werden als Ganzes übersprungen.
`parse_profile` und `parse_workspace` lesen dasselbe Format, nennen den Grund
aber in einem `ValueError`. Damit kann die Oberfläche übersprungene Einträge
melden. Die Felder entsprechen den
[Datentypen der Architektur](architecture/feature-wave-2026-12.md).

```json
{
  "agent_profiles": [
    {"name": "Review", "cli": "codex", "env": {"CODEX_HOME": "~/.codex-review"}},
    {"name": "Plan", "cli": "agy", "effort": "medium", "plan_mode": true}
  ],
  "agent_workspaces": [
    {"main_dir": "~/repo", "extra_dirs": ["/srv/Wissen"]}
  ]
}
```

Das Profil braucht `name` und `cli` (`claude`, `codex`, `agy`, `gemini` oder
`hermes`). Optional sind `model`, `effort`, die booleschen Schalter
`autonomous` und `plan_mode` sowie `env`. Leere Angaben für `model` und
`effort` bedeuten „keine Vorgabe“.

### Ordner

`main_dir` muss absolut sein oder mit `~` beginnen. Relative Angaben werden
abgelehnt, weil ihr Ziel vom aktuellen Terminalordner und von `CDPATH`
abhinge. Relative Zusatzordner beziehen sich auf das Haupt-Repository.
Blitztext löst `~` selbst auf, denn in Anführungszeichen tut die Shell das
nicht. Es prüft weder die Existenz der Ordner noch die Modellverfügbarkeit.

### Umgebungsvariablen

Namen müssen `[A-Za-z_][A-Za-z0-9_]*` entsprechen. Werte sind wörtliche
Zeichenketten; nur `~` allein oder `~/` am Anfang wird aufgelöst.

- **Immer abgelehnt:** `PATH`, `ENV`, `BASH_ENV`, `NODE_OPTIONS`, `LD_*` und
  `PYTHON*`. Sie können anderen Code starten als den gewählten Agenten.
- **Nur mit `autonomous=True`:** Namen, die auf Freigaben oder Hooks zielen.
  Das sind Namen mit einem der Teile `YOLO`, `HOOK(S)`, `ACCEPT`, `APPROV…`,
  `PERMISSION(S)`, `BYPASS` oder `TRUST(ED)`, etwa `HERMES_ACCEPT_HOOKS`.
  Der Wert spielt keine Rolle. `to_shell_line` prüft das am Flag in `argv`.

Die Listen decken nicht jede Wirkung ab. Ein `CODEX_HOME` kann zum Beispiel
auf eine Konfiguration mit weitgehenden Rechten zeigen. Die Oberfläche soll
deshalb alle Variablen neben der Zeile anzeigen.

Nur vertrauenswürdige Profile und keine Geheimnisse verwenden. Die Zeile
kann in Zwischenablage, Prozessliste und Shell-Verlauf sichtbar sein.

### Quoting und Prompt

Die Ausgabe ist ein Shell-Befehl für Bash. `shlex.quote` schützt jedes
Argument und jeden Umgebungswert. Zeilenumbrüche bleiben innerhalb des
zitierten Prompts erhalten, sodass sich ein Befehl über mehrere sichtbare
Zeilen erstrecken kann.

- Bei Claude und Codex beendet `--` die Optionen und bei Claude auch die
  Liste der Zusatzordner. Antigravity und Gemini binden den Prompt mit `=`
  direkt an die Option. Relative Zusatzordner mit führendem Minus erhalten `./`.
- Claude könnte einen Prompt wie `update` oder `purge` trotz `--` als
  Unterbefehl lesen. Ein Prompt ohne Leerraum erhält deshalb ein Leerzeichen
  am Ende.
- Im Prompt wird `\r\n` zu `\n`, und Tabs werden zu Leerzeichen. In allen
  anderen Angaben führen Tabs zu einem `ValueError`.
- Steuerzeichen (C0 außer Zeilenumbruch, DEL, C1) und Unicode-Zeichen für die
  Schreibrichtung wie U+202E werden überall abgelehnt. Sie könnten das
  Terminal steuern oder die angezeigte Zeile verfälschen.

**Aliase gelten weiterhin.** Die Zeile ruft den Agenten über seinen Namen auf.
Mit `alias claude='claude --dangerously-skip-permissions'` startet auch eine
Zeile ohne „Alle Rechte“ autonom. `type claude` zeigt, was die Shell startet.

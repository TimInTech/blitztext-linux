<div align="center">
  <h1>Blitztext Linux</h1>
  <p><strong>Dein lokaler KI-Sprachassistent für Linux-Desktops unter Wayland</strong></p>

  <p>
    <a href="https://timintech.github.io/blitztext-linux/"><img src="https://img.shields.io/badge/🌐_Webseite-blitztext--linux-2ea44f?style=for-the-badge" alt="Webseite"></a>
  </p>

  <p>
    <a href="https://github.com/TimInTech/blitztext-linux/actions/workflows/blitztext-linux-ci.yml"><img src="https://github.com/TimInTech/blitztext-linux/actions/workflows/blitztext-linux-ci.yml/badge.svg" alt="Blitztext Linux CI"></a>
    <a href="LICENSE"><img src="https://img.shields.io/badge/Lizenz-MIT-yellow.svg" alt="Lizenz: MIT"></a>
    <img src="https://img.shields.io/badge/Plattform-Ubuntu%2FKubuntu%20%2B%20Wayland-blue" alt="Plattform">
  </p>
  <p><a href="README.md">🇬🇧 English</a> | <strong>🇩🇪 Deutsch</strong></p>
  <p><i>Sprache per Hotkey aufnehmen, lokal oder online transkribieren, optional per LLM umschreiben und direkt in die aktive Anwendung einfügen.</i></p>
  <p><strong>🔗 Webseite: <a href="https://timintech.github.io/blitztext-linux/">timintech.github.io/blitztext-linux</a></strong></p>
</div>

<div align="center">
  <img src="website/public/screenshots/demo-de.gif" alt="Demo: Alt gedrückt halten und sprechen, goldene Wellen folgen der Stimme; Blitztext transkribiert lokal, zeigt die Ergebniskarte und fügt den Text in die aktive Anwendung ein; danach öffnet Strg+P das Prompt-Fenster, das aus dem Diktat einen kopierbaren Agenten-Prompt macht" width="720">
  <br>
  <sub><kbd>Alt</kbd> gedrückt halten (Standard-Hotkey), sprechen, loslassen — das Transkript landet direkt in der aktiven Anwendung. Mit <kbd>Strg</kbd>+<kbd>P</kbd> wird daraus ein Prompt für deinen Coding-Agenten.</sub>
</div>

> [!IMPORTANT]
> **Eigenständiger Linux-Port:** Dieses Repository enthält ausschließlich den Linux-Port von Blitztext – eine eigenständige Python 3/PyQt6-Implementierung, die unter **KDE Plasma mit Wayland** entwickelt und zusätzlich nativ unter **Ubuntu 26.04 GNOME mit Wayland** verifiziert wurde. Für die originale macOS-Version besuche bitte das [offizielle Haupt-Repository](https://github.com/cmagnussen/blitztext-app).

---

## Zweck

Blitztext Linux ist ein Hotkey-gesteuerter Sprachassistent, der gesprochene Sprache in Text umwandelt und direkt in die gerade aktive Anwendung einfügt. Die Transkription läuft standardmäßig lokal über Whisper; ein LLM-Schritt ist optional und wird nur genutzt, wenn du bewusst einen der KI-Workflows (Umformulierung, Ton-Filter, Emoji-Anreicherung) oder das Compose-Fenster auswählst. Alles bleibt auf deinem Rechner, solange du nicht bewusst einen Cloud-Anbieter (OpenAI, OpenRouter oder einen eigenen OpenAI-kompatiblen Endpunkt) für LLM- oder Cloud-Transkriptions-Funktionen aktivierst.

---

## Features

- **Mehrsprachige Oberfläche (EN/DE):** Schalte die App-Oberfläche zwischen Deutsch und Englisch um – unter **Einstellungen → Allgemein → „Sprache der Oberfläche"** (die Änderung greift nach einem Neustart der App).
- **Compose-Fenster:** Text eintippen, einfügen oder hineindiktieren, eine Text-Aktion wählen und von der KI umschreiben lassen — ganz ohne Mikrofon. Mit Tonfall-Auswahl, eigener Anweisung samt Prompt-Prüfung, Varianten-Navigation und Signatur-Unterstützung.
- **Prompt-Generator:** Ein diktiertes oder eingefügtes Vorhaben wird zu einem bearbeitbaren Prompt für einen Coding-Agenten (Claude Code, Codex, Antigravity, Gemini, Hermes oder allgemein). Siehe [Prompt-Generator](#prompt-generator).
- **Agent starten:** Aus gespeichertem Arbeitsbereich und Profil entsteht ein Terminalbefehl zum Kopieren; Blitztext führt ihn nie selbst aus. Siehe [Coding-Agenten starten](#coding-agenten-starten).
- **Diktat-Sammlungen:** Diktate in benannten Markdown-Dateien sammeln, lokal oder in einem Obsidian-Vault, und in einem kleinen Editor bearbeiten. Siehe [Diktat-Sammlungen](#diktat-sammlungen).
- **Befehle-Menü:** Gespeicherte Terminalbefehle aus einer Markdown-Datei über das Tray kopieren. Siehe [Befehle-Menü](#befehle-menü).
- **Einstellungen exportieren/importieren:** Deine Einstellungen (ohne API-Schlüssel) mit Änderungsvorschau auf einen anderen Rechner übertragen. Siehe [Einstellungen exportieren und importieren](#einstellungen-exportieren-und-importieren).
- **Eine Instanz:** Ein zweiter Start von Blitztext zeigt das laufende Fenster, statt ein weiteres Tray-Symbol anzulegen.
- **OpenRouter & eigene LLM-Endpunkte:** Nutze OpenRouter oder eine beliebige OpenAI-kompatible API als Alternative zu OpenAI für alle KI-Workflows.
- **Audio-Export:** Speichere die Vorlese-Ausgabe direkt am Player als MP3, Ogg Opus oder WAV; bereits erzeugtes Audio wird wiederverwendet statt neu erzeugt.
- **Audio-Import:** Ziehe Sprachnachrichten und andere Audiodateien auf das Hauptfenster, um sie lokal in wählbarer Reihenfolge zu transkribieren; siehe [docs/audio-import.md](docs/audio-import.md).
- **Eigennamen / Begriffe:** Erweitere das Vokabular der KI um eigene Begriffe, Namen oder Fachwörter für perfekte Transkriptionen.
- **Lokale Transkript-Bereinigung:** Vor dem Einfügen bzw. Umschreiben werden Füllwörter („äh“) und Stottern entfernt, Wörter mit denselben Buchstaben wie einer deiner Begriffe erhalten deine Schreibweise („Blitz Text“ → „Blitztext“), und optionale feste Regeln aus `workflows.replacements` in der `config.json` (`{"spoken": "n acht n", "written": "n8n"}`) werden angewendet. Ohne KI, alles andere bleibt unverändert.
- **Globale Hotkeys:** Jederzeit von überall im System aufnehmen.
- **Auto-Paste:** Erkennt Sprache und fügt sie direkt dort ein, wo der Cursor ist.
- **LLM-gestützte Workflows:** Lass die KI deine Sätze professionell umformulieren, emotional filtern oder mit passenden Emojis anreichern.
- **Lokale Verarbeitung:** Optional 100% offline für volle Privatsphäre.

### Die 5 Workflows und Hotkeys

Blitztext registriert globale Hotkeys via `evdev`. Mit diesen Kombinationen hast du die volle Kontrolle:

| Workflow | Hotkey | LLM? | Beschreibung |
| :--- | :--- | :---: | :--- |
| **Diktieren** | <kbd>Alt</kbd> (halten) | ❌ | Standard: Nimmt auf, solange die Taste gehalten wird, transkribiert und fügt den Text ein. Sehr kurze Tastendrücke unter 150 ms werden im Halten-Modus als Fehldruck verworfen. Aufnahmetaste und Halten/Umschalten-Modus sind unter **Einstellungen → Spracherkennung** konfigurierbar. |
| **Diktieren · lokal** | <kbd>Meta</kbd> + <kbd>Shift</kbd> + <kbd>H</kbd> | ❌ | Erzwingt eine reine **Offline-Transkription**. |
| **Diktieren & verbessern** | <kbd>Meta</kbd> + <kbd>Shift</kbd> + <kbd>T</kbd> | ✅ | Transkribiert und schreibt das Ergebnis mit der gewählten Text-Aktion um. |
| **Sachlich formulieren** | <kbd>Meta</kbd> + <kbd>Shift</kbd> + <kbd>D</kbd> | ✅ | Emotionale Entladung: Wandelt Frust in eine sachliche Nachricht um. |
| **Emojis ergänzen** | <kbd>Meta</kbd> + <kbd>Shift</kbd> + <kbd>E</kbd> | ✅ | Ergänzt deine Nachricht passend mit Emojis. |

> [!NOTE]
> **LLM-Workflows** (`Diktieren & verbessern`, `Sachlich formulieren`, `Emojis ergänzen`) setzen einen gültigen **API-Key** voraus. Siehe [Secrets](#secrets) weiter unten für die Konfiguration. Ohne diesen Key sind diese Funktionen im Menü und über die Hotkeys deaktiviert bzw. führen zu einer Fehlermeldung.

### KI-Workflows

Die KI-Workflows helfen bei Formulierung, Ton und Emojis. Die passenden Einstellungen findest du unter **Einstellungen → Text & KI**:

<div align="center">
  <img src="website/public/screenshots/settings-ai-de.png" alt="Einstellungen: Text &amp; KI" width="480">
  <br><br>
</div>

> [!IMPORTANT]
> **Das Feld „API-Key-Umgebung“ ist kein Eingabefeld für den geheimen
> API-Key.** Trage dort nur den Namen der Umgebungsvariable ein, für OpenAI
> beispielsweise `OPENAI_API_KEY` und für OpenRouter `OPENROUTER_API_KEY`.
> Der tatsächliche Schlüssel wird beim Speichern der Einstellungen weder in
> `config.json` noch automatisch in eine andere Datei geschrieben. Lege ihn
> separat in `~/.config/blitztext-linux/secrets.env` ab; `./run.sh` und der
> systemd-User-Service laden diese Datei beim nächsten Start. Eine vollständige
> Anleitung mit Dateiformat und Berechtigungen steht unter [Secrets](#secrets).

**LLM-Anbieter.** Blitztext unterstützt drei Anbieter-Modi, wählbar unter **Einstellungen → Text & KI → „LLM-Anbieter"**:

| Anbieter | Wann verwenden |
| :--- | :--- |
| **OpenAI** (Standard) | Standard-OpenAI-API mit `gpt-6-luna` oder einem anderen Modell. |
| **OpenRouter** | Zugriff auf hunderte Modelle über einen einzigen API-Key (`OPENROUTER_API_KEY`). Base-URL: `https://openrouter.ai/api/v1`. |
| **Eigener Endpunkt** | Jede OpenAI-kompatible API — „Base-URL" und „LLM-Modell" auf den Anbieter anpassen. |

Für OpenRouter `base_url` auf `https://openrouter.ai/api/v1` setzen und Modell wählen (z. B. `openai/gpt-6-luna`). Der Name der API-Key-Umgebungsvariable wird unter „API-Key-Umgebung" eingestellt.

**Text-Aktionen.** Das Umschreiben läuft über fünf klar getrennte Aktionen. Du wählst sie unter **Einstellungen → Text & KI → „Text-Aktion"**, im Compose-Fenster oder im ⋯-Menü des Haupt-Widgets:

| Text-Aktion | Wirkung |
| --- | --- |
| **Text verbessern** | Standard: sauber formatierter Text mit korrigierter Grammatik und Zeichensetzung; der gewählte **Ziel-Tonfall** greift. |
| **Kürzen** | Entfernt Füllwörter, Wiederholungen und Umwege, behält aber alle wesentlichen Informationen. |
| **Ausformulieren** | Macht aus Notizen und Fragmenten zusammenhängenden Fließtext — ohne neue Fakten zu ergänzen. |
| **Tonfall ändern** | Ändert gezielt nur den Tonfall (locker / neutral / professionell) und lässt Inhalt, Sprache und Absicht unverändert. |
| **Eigene Anweisung** | Deine eigene Anweisung aus dem Compose-Fenster („Wie soll dein Text klingen?“). **Speichern & für Diktate verwenden** überträgt sie zusätzlich auf den Workflow „Diktieren & verbessern“. |

> Der **Ziel-Tonfall** wirkt bei **Text verbessern** und **Tonfall ändern**. Ältere Konfigurationen mit den früheren neun Schreibstil-Vorlagen werden automatisch auf die nächstliegende Aktion migriert (z. B. „E-Mail – formell“ → **Tonfall ändern**, professionell). Eigennamen/Begriffe bleiben in allen Aktionen erhalten.

### Compose-Fenster

Das **Compose-Fenster** (`✍ Text bearbeiten…` im Tray-Menü oder über das Stift-Symbol im Hauptfenster-Widget) ermöglicht das Entwerfen, Umschreiben und Verfeinern von Texten mit der KI — ganz ohne Sprachaufnahme. Es eignet sich ideal zum Überarbeiten von E-Mails, Notizen oder Nachrichten, bevor sie eingefügt werden.

<div align="center">
  <br>
  <img src="website/public/screenshots/compose-de.png" alt="Compose-Fenster" width="540">
  <br><br>
</div>

**Öffnen:** Klick auf das Tray-Icon → **✍ Text bearbeiten…** oder Klick auf das goldene Stift-Symbol im Hauptfenster-Widget.

**Was du im Compose-Fenster tun kannst:**

| Element | Beschreibung |
| :--- | :--- |
| **Text-Aktion** | Wähle zwischen *Text verbessern*, *Kürzen*, *Ausformulieren*, *Tonfall ändern* oder *Eigene Anweisung*. |
| **Tonfall** | Erscheint dynamisch bei Auswahl von *Tonfall ändern* (Locker, Neutral, Professionell). |
| **Eigene Anweisung …** | Klappt eine eigene Prompt-Karte aus (*„Wie soll dein Text klingen?“*). **Verbessern** wendet sie für den aktuellen Entwurf an; **Speichern & für Diktate verwenden** speichert sie dauerhaft für kommende Sitzungen und Diktat-Workflows. |
| **Prompt prüfen** | Zeigt den exakt zusammengestellten System-Prompt samt Anweisungen vor dem Senden an das Sprachmodell. |
| **Sprachaufnahme hierher umleiten** | Ist diese Option aktiv, landen laufende Diktataufnahmen direkt im Entwurfsfeld statt in der aktiven Anwendung. |
| **Entwurf (linkes Feld)** | Text eintippen, einfügen oder direkt per Sprache hineindiktieren. |
| **Ergebnis (rechtes Feld)** | Zeigt die KI-generierte Fassung direkt neben dem Ausgangstext. |
| **Varianten-Navigation** | Die in dieser Sitzung erzeugten Ergebnisse bleiben verfügbar — über die Pfeile ‹ › oberhalb des Ergebnisfelds durchblätterbar. |
| **Kopieren** | Kopiert das Ergebnis in die Zwischenablage. |
| **Einfügen & Schließen** | Fügt das Ergebnis direkt in die aktive Anwendung ein und schließt das Compose-Fenster. |

<div align="center">
  <br>
  <img src="website/public/screenshots/compose-prompt-de.png" alt="Compose-Fenster mit eigener Anweisung und Prompt-Prüfung" width="540">
  <br>
  <sub>Eigene KI-Anweisungen direkt im Compose-Fenster formulieren und den System-Prompt vorab prüfen.</sub>
  <br><br>
</div>

> [!NOTE]
> Signatur und eigener Preset-Text werden unter **Einstellungen → Allgemein** konfiguriert („Signatur für Compose-Fenster“ und „Automatisch nach Generierung anfügen“). Gängige KI-Platzhalter wie `[Ihr Name]` oder `[Your Name]` werden dabei automatisch sauber ersetzt.

### Prompt-Generator

Der Prompt-Generator macht aus einem diktierten oder eingefügten Vorhaben einen Prompt für einen Coding-Agenten. Öffne ihn mit dem Prompt-Button im Hauptfenster, mit <kbd>Strg</kbd>+<kbd>P</kbd> (funktioniert in jedem Blitztext-Fenster) oder über **Prompt aus Diktat** im Tray-Menü.

<div align="center">
  <br>
  <img src="website/public/screenshots/prompt-de.png" alt="Prompt-Fenster mit diktierter Aufgabe, Analyse und erzeugtem Prompt" width="560">
  <br>
  <sub>Beispieltext; das Ergebnis kommt von deinem eingestellten KI-Anbieter.</sub>
  <br><br>
</div>

- **Aufgabe:** Lokal diktieren (**Lokal diktieren**), das **Letzte Diktat** laden oder Text eintippen bzw. einfügen. Weitere Diktate ergänzen deinen Entwurf.
- **Ziel:** Allgemein, Claude Code, OpenAI Codex, Google Antigravity, Gemini / AI Studio oder Hermes Agent — jedes Ziel hat ein eigenes Prompt-Profil (siehe [docs/prompt-targets.md](docs/prompt-targets.md), englisch).
- **Optionen:** *Verbessern*, *Kürzen* und *Offen* bestimmen die Formulierung; *Vertiefen* ergänzt einen Abschnitt mit vorgeschlagenem Ausgangsmaterial, Methoden und unabhängigen Prüfungen, *Analyse zeigen* blendet die vier Leitantworten dazu ein, *Prüfungen bündeln* ergänzt Arbeitsregeln für einen gemeinsamen Prüfdurchgang am Ende.
- **Ergebnis:** Der Prompt ist bearbeitbar. **Prompt kopieren** (<kbd>Strg</kbd>+<kbd>Umschalt</kbd>+<kbd>C</kbd>) ist die einzige Aktion, die die Zwischenablage berührt — Blitztext schickt den Prompt an keinen Agenten. Beim erneuten Erzeugen fragt das Fenster nach, bevor es einen von dir bearbeiteten Prompt ersetzt.

Zum Erzeugen brauchst du einen KI-Anbieter mit Modell und Schlüssel (**Einstellungen → Text & KI**); der Aufgabentext geht an diesen Anbieter. Das Diktieren ins Fenster funktioniert auch ohne.

### Coding-Agenten starten

**Agent starten** erstellt einen Terminalbefehl für einen interaktiven Coding-Agenten. Blitztext kopiert ihn nur; du prüfst ihn und fügst ihn in dein eigenes Terminal ein.

<div align="center">
  <br>
  <img src="website/public/screenshots/agent-de.png" alt="Dialog „Agent starten“ mit Arbeitsbereich, Profil und Befehlsvorschau" width="480">
  <br><br>
</div>

1. Lege unter **Einstellungen → Agenten** einen Arbeitsbereich (Hauptordner plus optionale Zusatzordner) und ein Profil an (Agenten-CLI, Modell, Denkstufe, „Nur lesen“ oder „Alle Rechte“, Umgebungsvariablen).
2. Öffne **Agent starten** über das Tray-Menü, das Stilmenü im Hauptfenster oder mit <kbd>Strg</kbd>+<kbd>Umschalt</kbd>+<kbd>A</kbd>. Wähle Arbeitsbereich und Profil; ein Prompt aus dem Prompt-Fenster ist vorbelegt und änderbar.
3. Prüfe die Befehlsvorschau und klicke auf **Befehl kopieren**. Bei Hermes, das keinen Startprompt annimmt, kopiert **Prompt kopieren** ihn separat.

Unterstützte Agenten-CLIs: `claude`, `codex`, `agy` (Google Antigravity), `gemini` und `hermes`. Details und Optionsreferenz: [docs/agent-launch.md](docs/agent-launch.md).

### Diktat-Sammlungen

Statt im einfachen Verlauf lassen sich Diktate in benannten Sammlungen sammeln — eine Markdown-Datei pro Sammlung, mit Zeitstempel für jeden Eintrag.

<div align="center">
  <br>
  <img src="website/public/screenshots/collections-de.png" alt="Sammlungen-Editor mit der Beispielsammlung Projektideen" width="560">
  <br><br>
</div>

- **Sammeln:** Schalte im Hauptfenster den Sammel-Schalter ein (oder **Diktate sammeln** im Tray-Menü) und wähle mit dem Pfeil daneben eine Sammlung. *Verlauf (Standard)* behält das bisherige Verhalten.
- **Speicherort:** **Einstellungen → Allgemein → Sammlungen**: ein lokaler Ordner (Standard `~/Blitztext-Notizen/Sammlungen`) oder ein Unterordner eines vorhandenen Obsidian-Vaults. Schlägt das Speichern fehl, bleibt das Diktat im Verlauf und in der Zwischenablage.
- **Editor:** <kbd>Strg</kbd>+<kbd>Umschalt</kbd>+<kbd>K</kbd> oder **Sammlungen bearbeiten…** im Auswahlmenü. Sammlungen anlegen, umbenennen und bearbeiten, die aktive festlegen (**Hier sammeln**), mit <kbd>Strg</kbd>+<kbd>S</kbd> speichern, die Datei in Obsidian öffnen (Vault-Speicher) oder den Text an den Prompt-Generator (**Als Prompt verwenden**) bzw. das Compose-Fenster (**Im Text-Editor**) übergeben. Ändert ein Diktat die Datei während du bearbeitest, entscheidest du beim Speichern.

### Befehle-Menü

**Befehle** im Tray-Menü listet Terminalbefehle aus einer Markdown-Datei (`## Gruppe`, `### Titel`, erster Codeblock = Befehl). Ein Klick auf einen Eintrag kopiert den Befehl; Blitztext führt ihn nie aus und fügt ihn nicht ein, Einträge mit Secret-Verdacht werden ausgeblendet. Die Datei ist `~/.config/blitztext-linux/snippets.md` (beim ersten Gebrauch mit Beispielen angelegt) oder eine Datei in deinem Vault.

<div align="center">
  <br>
  <img src="website/public/screenshots/tray-commands-de.png" alt="Befehle-Menü mit den Gruppen Docker und Git" width="380">
  <br><br>
</div>

### Einstellungen exportieren und importieren

**Einstellungen → Allgemein → Exportieren… / Importieren…** überträgt deine Konfiguration auf einen anderen Rechner.

<div align="center">
  <br>
  <img src="website/public/screenshots/settings-transfer-de.png" alt="Einstellungen: Reiter Allgemein mit den Schaltflächen Exportieren und Importieren" width="420">
  <br><br>
</div>

Die JSON-Datei enthält nie API-Schlüsselwerte (nur die Namen der Umgebungsvariablen), keinen Verlauf, kein Audio und keine Sammlungen. Der Import zeigt jede Änderung zuerst als *Alt → Neu*; Cloud-Verbindungen brauchen eine eigene Bestätigung. Vor dem Übernehmen wird die bisherige `config.json` als `config.json.bak-<Zeitstempel>` gesichert. Details: [docs/snippets-and-settings-transfer.md](docs/snippets-and-settings-transfer.md).

### Tastenkürzel

Kürzel in der App (die globalen Aufnahme-Hotkeys stehen [oben](#die-5-workflows-und-hotkeys)):

| Wo | Kürzel | Aktion |
| :--- | :--- | :--- |
| Hauptfenster | <kbd>Strg</kbd>+<kbd>E</kbd> | Compose-Fenster öffnen |
| Jedes Blitztext-Fenster | <kbd>Strg</kbd>+<kbd>P</kbd> | Prompt-Generator öffnen |
| Hauptfenster | <kbd>Strg</kbd>+<kbd>Umschalt</kbd>+<kbd>A</kbd> | **Agent starten** öffnen |
| Hauptfenster | <kbd>Strg</kbd>+<kbd>Umschalt</kbd>+<kbd>K</kbd> | Sammlungen-Editor öffnen |
| Prompt-Fenster | <kbd>Strg</kbd>+<kbd>Enter</kbd> / <kbd>Strg</kbd>+<kbd>Umschalt</kbd>+<kbd>C</kbd> | Prompt erzeugen / Prompt kopieren |
| Sammlungen-Editor | <kbd>Strg</kbd>+<kbd>S</kbd> | Sammlung speichern |
| Compose-Fenster | <kbd>Strg</kbd>+<kbd>Enter</kbd> | Verbessern (Entwurf) / Einfügen (Ergebnis) |
| Vorlese-Fenster | <kbd>Strg</kbd>+<kbd>Leertaste</kbd>, <kbd>Alt</kbd>+<kbd>←</kbd>/<kbd>→</kbd>, <kbd>Strg</kbd>+<kbd>E</kbd> | Wiedergabe/Pause, 10 s springen, Export |
| Verlaufsfenster | <kbd>Esc</kbd> | Schließen |

Weitere Dokumentation: [docs/agent-launch.md](docs/agent-launch.md) · [docs/prompt-targets.md](docs/prompt-targets.md) · [docs/snippets-and-settings-transfer.md](docs/snippets-and-settings-transfer.md) · [docs/audio-import.md](docs/audio-import.md)

### Tray-Symbol und Kontextmenü

Das Mikrofon im System-Tray ist dein Indikator für den aktuellen Zustand:

<div align="center">
  <table>
    <tr>
      <td align="center" width="25%">
        <img src="website/public/screenshots/tray-idle.png" width="60"><br><br>
        <b>Grün</b> (IDLE)<br>
        <i>Bereit — wartet auf deinen Einsatz.</i>
      </td>
      <td align="center" width="25%">
        <img src="website/public/screenshots/tray-recording.png" width="60"><br><br>
        <b>Rot</b> (RECORDING)<br>
        <i>Aufnahme läuft aktiv.</i>
      </td>
      <td align="center" width="25%">
        <img src="website/public/screenshots/tray-processing.png" width="60"><br><br>
        <b>Orange</b> (TRANSCRIBING)<br>
        <i>Magie läuft (Transkription / KI-Umformulierung).</i>
      </td>
      <td align="center" width="25%">
        <img src="website/public/screenshots/tray-error.png" width="60"><br><br>
        <b>Grau</b> (ERROR)<br>
        <i>Ups, etwas ist schiefgelaufen.</i>
      </td>
    </tr>
  </table>
</div>

Das Tray-Kontextmenü gibt dir schnellen Zugriff auf alle Workflows, das Compose-Fenster, den Prompt-Generator, Agent starten, Text-Aktionen, Diktat-Modus und Sammlungen, Verlauf, Vorlesen, das Befehle-Menü und die Einstellungen:

<div align="center">
  <br>
  <img src="website/public/screenshots/tray-menu-de.png" alt="Tray-Kontextmenü" width="300">
  <br><br>
</div>

> [!NOTE]
> Steht im Desktop-Environment kein Tray-Bereich zur Verfügung, fällt das Icon auf das System-Theme `audio-input-microphone` zurück; die Farbkodierung greift dann ggf. nicht.

### Hauptfenster: Single-Panel-Widget

Das Hauptfenster ist ein kompaktes, rahmenloses Desktop-Widget mit einheitlicher dunkler Ästhetik, edlen Gold-Akzenten und direkter visueller Rückmeldung:

<div align="center">
  <table>
    <tr>
      <td align="center" width="25%">
        <img src="website/public/screenshots/main-idle-de.png" width="170"><br><br>
        <b>Bereit</b><br>
        <i>Wartet auf Sprach- oder Mausklick-Eingabe.</i>
      </td>
      <td align="center" width="25%">
        <img src="website/public/screenshots/main-recording-de.png" width="170"><br><br>
        <b>Aufnahme</b><br>
        <i>Laufender Timer und Audiowellen-Balken.</i>
      </td>
      <td align="center" width="25%">
        <img src="website/public/screenshots/main-processing-de.png" width="170"><br><br>
        <b>Verarbeitung</b><br>
        <i>Rotierender goldener Fortschrittsring.</i>
      </td>
      <td align="center" width="25%">
        <img src="website/public/screenshots/main-menu-de.png" width="170"><br><br>
        <b>Aktions-Menü</b><br>
        <i>Details zur gewählten Seite: Aktion, Stil, KI-Anbieter, Whisper-Modell.</i>
      </td>
    </tr>
  </table>
</div>

- **Zentrales Gold-Mikrofon:** Markanter kreisrunder Button mit metallischem Farbverlauf und Blitz-Aussparung. Klick startet oder beendet die Aufnahme.
- **Dynamische visuelle Rückmeldung:**
  - **Bereit (IDLE):** Grüner Statuspunkt und Zeitanzeige (`Bereit: 00:00`).
  - **Aufnahme (RECORDING):** Gelber Statuspunkt, sekundengenaue Zeitanzeige und animierte Wellenbalken links und rechts des Mikrofons.
  - **Verarbeitung (TRANSCRIBING):** Rotierender goldener Kreisbogen um das Mikrofon (`Transkribiere…`).
- **Lokal | Mit KI** – Ein Klick auf „Lokal“ hält die Spracherkennung auf deinem Rechner. „Mit KI“ und der Transkriptions-Hotkey nutzen das eingestellte Backend, das Audio an einen Cloud-Dienst senden kann. Monitor und Wolke zeigen den Audioweg. Der Tooltip nennt Modell und Backend. Bei „Mit KI“ bearbeitet der KI-Anbieter anschließend den Text.
- **Aktion und Stil** – Unter „Mit KI“ wählst du die Aktion direkt. Bei „Verbessern“ findest du daneben den Stil und im Stilmenü „Eigene Anweisung …“.
- **Kompakte Werkzeugleiste:**
  - ✍ **Compose-Button** (hervorgehobenes Stift-Symbol): Öffnet das Entwurfsfenster für Texteingabe und KI-Verfeinerung.
  - 🕒 **Verlauf-Button** (mit Zähler-Badge): Öffnet den Transkript- und Diktat-Verlauf.
  - 🔊 **Vorlesen-Button** (Lautsprecher-Symbol): Öffnet das TTS-Fenster zur Sprachausgabe.
  - **Prompt-Button** (Sprechblase mit Prompt-Zeichen): Öffnet den [Prompt-Generator](#prompt-generator) (<kbd>Strg</kbd>+<kbd>P</kbd>).
- **Sammel-Schalter** sammelt Diktate; der Pfeil daneben wählt eine [Sammlung](#diktat-sammlungen). Während der Aufnahme kannst du das Diktat an derselben Stelle verwerfen.
- **Zahnrad** – Unter „Spracherkennung“ wählst du Backend, Whisper-Modell und Sprache. Bei größeren Modellen bestätigst du den möglichen Download beim Speichern. „Text & KI“ enthält Anbieter, Modellname, Endpunkt und Schlüsselvariable. Ein Wechsel erfordert den passenden Schlüssel. „Verbindung testen“ sendet einen festen Testtext an den ausgewählten Anbieter und kann Kosten verursachen.
- **Hilfe-Knopf** (Fragezeichen) – Kurzer Überblick über die Funktionen, deine Aufnahme-Taste und die Tastenkürzel.

*Das Widget öffnet sich beim Start sowie über den Tray-Eintrag **Fenster anzeigen** oder einen Klick auf das Tray-Icon. Schließen blendet das Widget aus — die App läuft im Hintergrund im Tray weiter.*

### Diktat, Verlauf und Vorlesen

Zusätzlich zu den Workflows bietet das Tool drei Komfort-Funktionen:

<div align="center">
  <br>
  <img src="website/public/screenshots/history-de.png" alt="Verlauf" width="320">
  &nbsp;&nbsp;
  <img src="website/public/screenshots/tts-de.png" alt="Vorlesen" width="340">
  <br><br>
</div>

| Menüpunkt | Beschreibung |
| :--- | :--- |
| **Diktat-Modus** | Umschalter. Ist er aktiv, werden alle Transkripte als Diktat-Einträge gesammelt und einzeln als Markdown-Datei gespeichert. Im Verlauf erscheint dann eine Schaltfläche **Zusammenführen**, die alle Einträge kombiniert und in die Zwischenablage kopiert. |
| **Verlauf…** | Öffnet ein Fenster mit den letzten Transkripten. Pro Eintrag: In Zwischenablage kopieren oder löschen. Der **Schließen**-Knopf oder <kbd>Esc</kbd> schließt das Fenster. |
| **Vorlesen…** | Lässt dir beliebigen Text vorlesen — lokal per **Piper TTS** (inklusive Stimmenauswahl). Der Player bietet Wiedergabe/Pause, ±10 s, einen verschiebbaren Fortschrittsbalken und Tempo und hebt den gerade gelesenen Absatz hervor. **Exportieren** (MP3, Ogg Opus, WAV) nutzt das bereits erzeugte Audio: Jeder Absatz wird pro Stimme und Tempo nur einmal erzeugt, auch beim erneuten Abspielen; Springen bewegt sich nur in bereits erzeugtem Audio. Das Audio liegt im Laufzeitverzeichnis des Benutzers (Limit 256 MiB, wird beim Abmelden gelöscht; Details in [docs/read-aloud.md](docs/read-aloud.md), englisch). Tastenkürzel: <kbd>Strg</kbd>+<kbd>Leertaste</kbd> Wiedergabe/Pause, <kbd>Alt</kbd>+<kbd>←</kbd>/<kbd>→</kbd> springen, <kbd>Strg</kbd>+<kbd>E</kbd> Export. |

> [!NOTE]
> **Diktat-Notizen** werden ausschließlich in einen Ordner **innerhalb des Home-Verzeichnisses** geschrieben (Schutz gegen Pfad-Ausbruch), mit Berechtigungen `0o600`.

> [!IMPORTANT]
> **Piper TTS** muss für die Vorlesefunktion (sowie Stimmen) installiert sein:
> ```bash
> .venv/bin/pip install piper-tts
> # Stimmen (.onnx + .onnx.json) nach ~/.local/share/piper-voices/ legen
> ```
> Fehlt Piper oder eine Stimme, zeigt das Vorlese-Fenster einen Installationshinweis; alle übrigen Funktionen bleiben nutzbar. Optionale Desktop-Benachrichtigungen nutzen `notify-send` (Paket `libnotify-bin`).

> [!NOTE]
> Das OpenAI-Cloud-Vorlesen wurde in v0.9.2 entfernt, weil OpenAI `gpt-4o-mini-tts` am 06.01.2027 abschaltet und der Ersatz den Text nicht unbedingt wortgetreu spricht. Vorlesen nutzt jetzt immer Piper, lokal.

---

## Installation & Start

### Schnellinstallation (empfohlen)

Der einfachste Weg, um Blitztext auf deinem System bereitzustellen:

```bash
sudo apt install git
git clone https://github.com/TimInTech/blitztext-linux.git
cd blitztext-linux
bash scripts/install.sh
```

`git` ist auf Ubuntu Desktop 24.04 nicht vorinstalliert; auf Kubuntu ändert die erste Zeile nichts.

**Was macht das Skript?**
Es erledigt alles automatisch und lässt sich aus demselben Checkout erneut ausführen:
1. Prüft dein System (Ubuntu/Debian) & Python-Version.
2. Installiert fehlende Systempakete (inkl. `pipx`).
3. Fragt den Betriebsmodus ab: globale Hotkeys mit `input`-Gruppe oder nur Fenster/Tray ohne globale Hotkeys.
4. Richtet eine `.venv` Umgebung ein und installiert `openai-whisper`/`faster-whisper`.
5. Bereitet `ydotool.service` vor, installiert den systemd-User-Service und
   aktiviert ihn für den Autostart, ohne ihn sofort zu starten.

> **Vorhandener Dienst:** Schritt 5 überschreibt `~/.config/systemd/user/blitztext-linux.service` ohne Nachfrage und ohne Backup und führt danach `systemctl --user daemon-reload` aus, was ein laufendes Blitztext beenden kann. Ein erneuter Lauf im selben Checkout schreibt eine identische Datei; ein Lauf aus einem zweiten Checkout richtet den Dienst auf diesen Checkout aus. Läuft Blitztext schon als Dienst, stoppe ihn vorher (`systemctl --user stop blitztext-linux`) und kopiere die alte Unit-Datei, falls du sie behalten willst. `install.sh` kennt keine Option, den Dienst auszulassen; für eine Installation ohne Dienst nutze die manuelle Installation unten (sie richtet keinen Dienst ein).

### Nach der Installation

1. **Neustart nur erforderlich, wenn du den Hotkey-Modus gewählt hast** (oder ab-/anmelden), damit die Gruppe `input` aktiv wird. Danach checken:
   ```bash
   bash scripts/verify.sh
   ```
2. **Manuell testen:**
   ```bash
   ./run.sh
   ```
   `run.sh` lädt `~/.config/blitztext-linux/secrets.env` aus deinem echten `$HOME`; lege die Datei vorher an, wenn du Cloud-Funktionen nutzen willst (siehe [Secrets](#secrets)). Für einen Test mit anderem `HOME` starte stattdessen direkt `.venv/bin/python app/blitztext_linux.py`.
   *(Erscheint das Tray-Symbol und reagieren die Hotkeys? Dann lief alles glatt!)*

   In einer X11-Sitzung (z. B. „Ubuntu on Xorg") braucht Qt ab 6.5 das Paket `libxcb-cursor0`, das Ubuntu Desktop 24.04 nicht mitbringt; `scripts/install.sh` installiert es. Bricht `./run.sh` trotzdem mit `xcb-cursor0 or libxcb-cursor0 is needed` ab, mit `sudo apt install libxcb-cursor0` nachinstallieren. Wayland-Sitzungen brauchen es nicht.
3. **Den bereits aktivierten Autostart-Dienst jetzt starten:**
   ```bash
   systemctl --user start blitztext-linux
   ```

Coding-Agent-CLIs (Claude Code, Codex, Antigravity, Gemini, Hermes) gehören nicht zur Installation; installiere die gewünschten separat (siehe [Coding-Agenten starten](#coding-agenten-starten)).

> **Stand Ubuntu 26.04 GNOME / Wayland (verifiziert am 10.08.2026):** Eine
> saubere Installation mit Python 3.14.4 bestand `scripts/verify.sh` vor der
> ersten Benutzerkonfiguration mit 17 PASS, 0 FAIL, 0 WARN und danach mit
> 18 PASS, 0 FAIL, 0 WARN. Hauptfenster, GNOME-AppIndicator-Tray, Audioaufnahme,
> lokale `openai-whisper`-Transkription, globaler Left-Alt-Hotkey,
> Wayland-Zwischenablage, `ydotool`-Auto-Paste und der Autostart als
> systemd-User-Service wurden in der echten Desktop-Sitzung ausgeführt. Diese
> Verifikation gilt für die native Installation, nicht für das experimentelle
> Flatpak-Manifest.

<details>
<summary><b>Autostart wieder deaktivieren</b></summary>

```bash
systemctl --user stop blitztext-linux
systemctl --user disable blitztext-linux
```
</details>

<details>
<summary><b>Manuelle Installation (Diagnose / Experten)</b></summary>

Falls du gezielt debuggen möchtest, anstatt `scripts/install.sh` zu nutzen:

**1. Systempakete (apt)**
```bash
sudo apt install pulseaudio-utils wl-clipboard xclip ydotool ffmpeg python3-venv python3-evdev build-essential python3-dev socat pipx libxcb-cursor0
```

| Paket | Zweck |
| :--- | :--- |
| `pulseaudio-utils` | `parec` für die Audioaufnahme via PulseAudio/PipeWire |
| `wl-clipboard` / `xclip` | Zwischenablage unter Wayland (`wl-copy`) bzw. X11-Fallback |
| `ydotool` | Simuliert automatisches Einfügen, wenn `ydotoold` läuft. Ubuntu 24.04s apt-Paket für ydotool 0.1.8 enthält nur den Client; ein zusätzlicher Daemon ist nötig. Blitztext nutzt mit 0.1.8 symbolische Tastenkombinationen und mit ydotool ≥ 1.0 rohe Keycodes. |
| `ffmpeg` | Audio-Konvertierungen |
| `python3-evdev` | Eingabegeräte-Zugriff für den systemweiten Hotkey-Daemon |
| `socat` | Optionale Socket-Kommunikation |
| `pipx` | Isolierte Installation von Whisper-Engines |
| `libxcb-cursor0` | Von Qt ≥ 6.5 für das X11-Plattform-Plugin (`xcb`) benötigt |

**2. evdev-Rechte vergeben**
```bash
sudo usermod -aG input $USER
```

**3. Virtuelle Umgebung & Python-Pakete**
Innerhalb der venv zuerst das CPU-only-PyTorch-Wheel installieren, damit nicht versehentlich große CUDA-Wheels heruntergeladen werden:
```bash
python3 -m venv .venv
source .venv/bin/activate
pip install --upgrade pip
pip install --index-url https://download.pytorch.org/whl/cpu torch
pip install "PyQt6>=6.4.0" "evdev>=1.6.0" "openai>=1.55.3" "pytest>=7.3.2" openai-whisper faster-whisper "av<19" "setuptools>=84.1.0"
```

Das ist dieselbe Liste wie in `scripts/install.sh`. Die Mindestversionen sind die niedrigsten, mit denen die Testsuite mit `-W error::DeprecationWarning` besteht (Python 3.12 und 3.14). `av<19` ist nötig, weil PyAV 19 ein Argument entfernt hat, das faster-whisper noch übergibt (lokale Transkription scheitert mit `open() got an unexpected keyword argument 'metadata_errors'`). `setuptools>=84.1.0` ist nötig, weil torch es ab Python 3.12 verlangt und der PyTorch-CPU-Index nur eine alte Version mit bekannten Schwachstellen liefert. Älterem PyQt6 fehlt `QFormLayout.setRowVisible`; älteres openai scheitert am aktuellen httpx (`unexpected keyword argument 'proxies'`). Die Tests mocken die Transkription und legen deshalb kein Minimum für `openai-whisper`, `faster-whisper` oder `torch` fest.

Die manuelle Installation richtet keinen systemd-Dienst ein; starte die App mit `./run.sh` (oder baue dir eine eigene Unit nach `systemd/blitztext-linux.service`).

**4. Whisper-Engine als Alternative via pipx**
Falls du `openai-whisper` losgelöst von der venv installieren möchtest, nutze
den vorhandenen System-Interpreter. Der verifizierte Ubuntu-26.04-Pfad verwendet
die Projekt-venv mit Python 3.14.4; pipx ist dort nicht erforderlich:
```bash
pipx install --python "$(command -v python3)" --pip-args="--extra-index-url https://download.pytorch.org/whl/cpu" openai-whisper
pipx inject --pip-args="--extra-index-url https://download.pytorch.org/whl/cpu" openai-whisper faster-whisper   # optional, für beschleunigte Ausführung
```
Ohne den zusätzlichen Index zieht pip die CUDA-Variante von PyTorch (rund 3 GB Download inklusive der `nvidia-*`-Pakete); mit ihm wird die CPU-Variante installiert.

**5. ydotool prüfen**
```bash
systemctl --user start ydotool.service
```
Liefert `apt` nur ydotool 0.1.x (Ubuntu 24.04/22.04), ydotool ≥ 1.0 aus dem Quellcode bauen:
```bash
sudo apt install cmake build-essential scdoc git
git clone --depth 1 --branch v1.0.4 https://github.com/ReimuNotMoe/ydotool.git
(cd ydotool && cmake -B build -DCMAKE_BUILD_TYPE=Release && make -C build && sudo make -C build install)
systemctl --user enable --now ydotool.service   # nutzt /usr/local/bin/ydotoold
```

**6. Anwendung starten**
```bash
./run.sh
```
</details>

---

## Aufnahme verwerfen

Während einer Aufnahme erscheint **Verwerfen** direkt bei der Aufnahmesteuerung und im Tray-Menü. Die Aktion beendet die Aufnahme und löscht das temporäre Audio, ohne Transkription oder KI-Verarbeitung zu starten. **Stopp** beendet und verarbeitet die Aufnahme weiterhin. Vorhandener Text und Verlauf bleiben beim Verwerfen erhalten.

## Updates aus den Einstellungen

Unter **Einstellungen → Updates → Nach Updates suchen** eine neue Version prüfen und mit **Update herunterladen und installieren** einspielen. Öffentliche stabile GitHub-Releases benötigen weder GitHub-Konto noch Token, Git-Installation oder `git pull`. Die Prüfung erfolgt auf Knopfdruck; beim bloßen Öffnen der Einstellungen wird nichts geladen. Nach der Installation Blitztext beenden und erneut öffnen.

Updates werden separat im Datenverzeichnis des Benutzers vorbereitet. Konfiguration, Zugangsdaten und Modell-Caches bleiben an ihren bisherigen Orten. Schlägt Download oder Vorbereitung fehl, bleibt die bisherige Version ausgewählt. Die erste Vorbereitung kann mehrere Minuten dauern und benötigt freien Speicher für eine separate Python-Umgebung. Die Erstinstallation stellt weiterhin die Systempakete bereit; ein App-Update benötigt keine Administratorrechte und führt `install.sh` nicht erneut aus.

Der Updatekanal setzt eine Version voraus, die den Updater bereits enthält. Ältere Installationen müssen diese einmal über den bisherigen Installationsweg beziehen. Experimentelle Flatpak-Builds verwenden ihren eigenen Paketweg.

Für Release-Ersteller: Ein stabiles Release mit Tag `vX.Y.Z` veröffentlichen, passend zu `app/__init__.py`. Der Release-Workflow baut das versionierte Updatearchiv samt Prüfsumme und hängt es an das Release. Solange diese Dateien fehlen, meldet die App, dass das Release noch nicht installierbar ist. Paketaufbau und Wiederherstellung stehen in der [Update-Dokumentation](docs/release-updates.md).

## Konfiguration

Alles wird lokal unter `~/.config/blitztext-linux/config.json` gespeichert (bzw. unter `$XDG_CONFIG_HOME/blitztext-linux/config.json`, wenn `XDG_CONFIG_HOME` auf einen absoluten Pfad gesetzt ist). Diese Datei enthält keine Secrets — der OpenAI-/OpenRouter-Key wird aus einer Umgebungsvariable gelesen (siehe [Secrets](#secrets)). Die Konfigurationsdatei lässt sich direkt aus den Einstellungen öffnen: **Einstellungen → Allgemein → „Konfigurationsdatei öffnen"**.

Der Einstellungs-Dialog enthält Spracherkennung, Text & KI, Allgemein und Updates:

<div align="center">
  <img src="website/public/screenshots/settings-speech-de.png" alt="Einstellungen: Spracherkennung" width="480">
  <br><i>Spracherkennung — Whisper-Modell, Backend, Sprache, Hotkey-Modus und Aufnahmetaste.</i><br><br>
  <img src="website/public/screenshots/settings-ai-de.png" alt="Einstellungen: Text &amp; KI" width="480">
  <br><i>Text &amp; KI — System-Prompt, API-Key-Umgebung, LLM-Anbieter, Base-URL, Modell, Text-Aktion und Emoji-Dichte.</i><br><br>
  <img src="website/public/screenshots/settings-general-de.png" alt="Einstellungen: Allgemein" width="480">
  <br><i>Allgemein — Auto-Paste, Diktat-Notizordner, Verlaufsgröße, Sprache der Oberfläche und Signatur.</i><br><br>
</div>

> [!IMPORTANT]
> Die Konfigurationsdatei wird automatisch mit restriktiven Dateiberechtigungen (**`0o600` / `chmod 600`**) gespeichert.

<details>
<summary><b>Beispiel-Konfiguration & Felderklärung</b></summary>

```json
{
  "model": "base",
  "language": "de",
  "ui_language": "de",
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

- **model**: Whisper-Modellgröße (`tiny`, `base`, `small`, `medium`, `large`, `large-v2`, `large-v3`, `large-v3-turbo`). Standard: `base`.
- **language**: Transkriptions-Sprache (`de`, `en`) oder `auto`.
- **ui_language**: Sprache der App-Oberfläche (`de` oder `en`). Standard: `de`. Änderungen greifen nach einem Neustart.
- **backend**: `openai-whisper` oder `faster-whisper` (lokal), oder `openrouter` / `openai-cloud` (Cloud-Transkription mit `openai/gpt-transcribe` / `gpt-transcribe`). **Datenschutz:** Bei einem Cloud-Backend wird die Aufnahme an OpenRouter bzw. OpenAI gesendet; der Schlüssel kommt aus `OPENROUTER_API_KEY` / `OPENAI_API_KEY` (oder den konfigurierten Variablennamen) und wird nie in der Config gespeichert. Der Workflow *Lokal* transkribiert immer lokal mit `faster-whisper`, auch wenn ein Cloud-Backend eingestellt ist.
- **hotkey_mode**:
  - `toggle`: Einmal drücken startet, erneutes Drücken beendet.
  - `hold`: Aufnahme läuft solange der Hotkey gedrückt wird. Tastendrücke unter 150 ms werden verworfen; leere Aufnahmen kehren ohne dauerhaften Fehlerzustand zu Bereit zurück.
- **transcription_hotkey**: Aufnahmetaste, die vom globalen Hotkey-Daemon überwacht wird. Standard: `KEY_LEFTALT`.
- **openai_api_key_env**: Name der Umgebungsvariable für den API-Key. Standard: `OPENAI_API_KEY`. Für OpenRouter: `OPENROUTER_API_KEY`.
- **llm_provider**: `openai` (Standard), `openrouter` oder `custom`.
- **llm_base_url**: Eigene API-Base-URL. Leer = OpenAI-Standard. Für OpenRouter: `https://openrouter.ai/api/v1`.
- **llm_model**: Modellname beim Anbieter, z. B. `gpt-6-luna` (OpenAI) oder `openai/gpt-6-luna` (OpenRouter).
- **autopaste**: Fügt per `ydotool` ein.
- **always_on_top**: Hält das Hauptfenster über anderen Fenstern (Standard `false`). Unter Wayland läuft die App dafür über XWayland, weil natives Wayland das nicht kennt; wirkt nach einem Neustart.
- **paste_key_delay_ms**: Verzögerung in Millisekunden zwischen simulierten Tastenereignissen für Auto-Paste. Standard: `80`.
- **audio_device**: Name der Audioquelle.
- **notes_folder**: Ordner für Diktat-Notizen; er muss innerhalb deines Home-Verzeichnisses liegen. Standard: `~/Blitztext-Notizen`.
- **history_size**: Anzahl der zuletzt gespeicherten Transkripte im Verlaufsfenster. Auf 10-100 begrenzt. Standard: `50`.
- **compose_signature_text**: Signaturtext, der im Compose-Fenster angehängt wird.
- **compose_signature_auto_append**: Signatur nach jeder Generierung im Compose-Fenster automatisch anhängen (`true`/`false`).
- **compose_custom_preset_text**: Freier System-Prompt für die Option „Eigenes Preset…" im Compose-Fenster.
- **tts_provider**: Immer `piper` (lokal). Das OpenAI-Cloud-Vorlesen wurde in v0.9.2 entfernt; alte `tts_openai_*`-Schlüssel werden ignoriert.
- **tts_voice**: Stimmenname für den aktiven TTS-Anbieter. Standard: `""` = Piper-Standardstimme.
- **tts_speed**: Sprechgeschwindigkeit für „Vorlesen" als Multiplikator. Standard: `1.0`.
- **workflows**: Feintuning von Tonalität (`text_improver_tone`), Text-Aktion (`writing_preset`), Emojis (`emoji_density`) und dem Dampf-Prompt (`dampf_system_prompt`).
</details>

---

## Secrets

API-Keys werden niemals in `config.json` gespeichert — sie werden zur Laufzeit aus Umgebungsvariablen gelesen.

**Empfohlen: `secrets.env`.** Lege deine(n) Key(s) in `~/.config/blitztext-linux/secrets.env` ab, ein `NAME=WERT`-Paar pro Zeile — der Variablenname richtet sich nach dem unter **Einstellungen → Text & KI → „API-Key-Umgebung"** gewählten Anbieter (z. B. die OpenAI-Variable für OpenAI, die OpenRouter-Variable für OpenRouter), `WERT` ist der geheime Key von diesem Anbieter:

```bash
<VARIABLENNAME>=<dein-geheimer-wert>
```

`./run.sh` und der systemd-User-Service laden diese Datei automatisch. `config.json` speichert nur den *Namen* der zu lesenden Umgebungsvariable (`openai_api_key_env`), niemals den Key selbst.

- Welche Variable verwendet wird, hängt von **Einstellungen → Text & KI → „API-Key-Umgebung"** und dem gewählten LLM-Anbieter ab (`OPENAI_API_KEY` für OpenAI, `OPENROUTER_API_KEY` für OpenRouter, oder ein eigener Name für einen eigenen Endpunkt).
- Ohne gültigen Key sind die LLM-Workflows (`Diktieren & verbessern`, `Sachlich formulieren`, `Emojis ergänzen`) deaktiviert bzw. schlagen mit einer Fehlermeldung fehl; lokale Transkription und Piper-TTS funktionieren weiterhin.
- Committe niemals `secrets.env`, API-Keys oder Tokens in git. Sollte ein Key jemals offengelegt werden (z. B. versehentlich committet oder in ein Issue eingefügt), rotiere ihn sofort beim Anbieter.
- `config.json` wird mit restriktiven Rechten (`0o600`) geschrieben; die gleiche Erwartung gilt für `secrets.env`.

---

## Tests

Installiere die Testabhängigkeiten in die Projekt-venv und führe die Suite lokal aus:

```bash
.venv/bin/pip install -r requirements-dev.txt
.venv/bin/python -m pytest tests/
```

Mit `WHISPER_GUI_TESTS=1 QT_QPA_PLATFORM=offscreen .venv/bin/python -m pytest tests/` laufen zusätzlich die GUI-Tests (Hauptfenster, Compose-Fenster) — das ist derselbe Aufruf wie in der CI (Python 3.11, 3.12 und 3.14).

Die Recorder-Tests brauchen `XDG_RUNTIME_DIR`. Eine normale Desktop-Sitzung setzt die Variable; in Containern oder minimalen SSH-Sitzungen vorher anlegen, sonst schlagen die Tests mit `XDG_RUNTIME_DIR ist nicht gesetzt` fehl:

```bash
export XDG_RUNTIME_DIR="/tmp/runtime-$(id -u)" && mkdir -p -m 700 "$XDG_RUNTIME_DIR"
```

Bei einem eigenen `XDG_RUNTIME_DIR` darf kein übergeordnetes Verzeichnis für die Gruppe oder alle beschreibbar sein (unter Ubuntu macht die Standard-umask 002 neue Ordner zu 775); sonst verweigert der Recorder den Start mit `Unsicheres Elternverzeichnis der Recorder-Runtime`. Lege den Elternordner mit `mkdir -m 700` an.

`QT_QPA_PLATFORM=offscreen` (oder `minimal`) funktioniert auch in einer Shell ohne `WAYLAND_DISPLAY`/`DISPLAY`, z. B. einer reinen SSH-Sitzung. Weil Blitztext nur einmal läuft, zeigt ein zweiter Start lediglich das laufende Fenster und endet mit 0; für eine getrennte Testinstanz setze `XDG_RUNTIME_DIR` (und, damit deine echten Einstellungen unberührt bleiben, `XDG_CONFIG_HOME`) auf ein Scratch-Verzeichnis.

Headless-Systeme brauchen zusätzlich die Qt-Offscreen-Bibliotheken: `sudo apt install libegl1 libgl1 libxkbcommon0 libdbus-1-3`.

`bash scripts/verify.sh` führt sitzungsabhängige Diagnosen für X11-, Wayland- und Clipboard-Backends aus — hilfreich nach der Installation oder bei der Fehlersuche zu Hotkeys/Paste-Verhalten. Die Ausgabe ist Diagnosehilfe, kein Supportversprechen; siehe die dort ausgegebenen Kompatibilitätshinweise für deine Desktop-Sitzung.

---

## Flatpak-MVP-Status

`packaging/flatpak/` enthält einen **experimentellen** Flatpak-Manifest-Spike — kein Release-Kanal und nicht auf Flathub veröffentlicht.

- Das Manifest nutzt `org.kde.Platform`/`org.kde.Sdk` 6.10 (Python 3.13). Die vorherige Runtime 6.8 ist upstream seit 2025-12-02 EOL.
- Ein vollständiger lokaler Build gegen 6.10 war erfolgreich; die App startet in der Build-Sandbox (X11), und die Testsuite besteht unter Python 3.13.
- Innerhalb der Flatpak-Sandbox sind mehrere Funktionen bewusst deaktiviert oder eingeschränkt: keine globalen Hotkeys (kein evdev-/Input-Geräte-Zugriff), kein `ydotool`-Auto-Paste (Zwischenablage-Kopie funktioniert weiterhin über den Qt-Fallback), keine lokale Whisper-Transkription (aus `requirements-flatpak.txt` wegen der Größe ausgeklammert — Cloud-Transkription/LLM-Workflows funktionieren weiterhin mit `--share=network`) und keine Desktop-Benachrichtigungen (`notify-send` ist nicht gebündelt).
- Es gibt kein Signing, keine AppStream-Metadaten, kein `.desktop`-File und kein paketiertes Release für diesen Spike.

Details zu Manifest-Umfang, Build-Befehlen und bekannten Abweichungen von Flathub-Konventionen siehe [`packaging/flatpak/README.md`](packaging/flatpak/README.md).

---

## Bekannte Grenzen

- **Linux Exclusive:** Nur für Linux-Systeme.
- **Wayland Fokus:** Entwickelt für Wayland (`wl-clipboard`, `ydotool`).
- **Datenschutz:** Lokale Workflows bleiben zu 100% auf deinem Rechner. OpenAI oder OpenRouter wird nur bei Bedarf für LLM oder Cloud-Transkription (Backend `openrouter` / `openai-cloud`, das die Aufnahme sendet) kontaktiert.
- **Sicherheit (`evdev` & `input`-Gruppe):** Das Tool liest Input global über `/dev/input/event*`. Auf System-Ebene bedeutet dies, dass alle Prozesse des Benutzers Eingaben mitlesen könnten (Trade-off unter Wayland ohne XDG GlobalShortcuts). Nutze Blitztext nur in Umgebungen, denen du vertraust!
- **Flatpak-Sandbox:** Siehe [Flatpak-MVP-Status](#flatpak-mvp-status) oben — globale Hotkeys, Auto-Paste, lokales Whisper und Desktop-Benachrichtigungen sind innerhalb der Sandbox nicht verfügbar.

---

## Entwicklung

Dieses Projekt wurde mit Unterstützung künstlicher Intelligenz (AI-assisted) entworfen. Architektur, Code und Tests wurden manuell gesichtet und auf Funktion/Sicherheit lokal verifiziert. Siehe [CONTRIBUTING.md](CONTRIBUTING.md) für Hinweise, wie du Änderungen vorschlagen kannst.

<details>
<summary><b>Verzeichnisüberblick</b></summary>

```text
.
├── app/
│   ├── __init__.py
│   ├── audio_recorder.py   # PulseAudio/PipeWire-Aufnahme via parec
│   ├── blitztext_linux.py  # PyQt6-Hauptanwendung (System-Tray)
│   ├── compose_window.py   # Compose-Fenster für textbasiertes KI-Umschreiben
│   ├── config.py           # Konfigurations-Manager
│   ├── history_panel.py    # Transkript-Verlauf-Panel
│   ├── hotkey_service.py   # evdev-basierter Hotkey-Daemon
│   ├── i18n.py             # Übersetzungen (DE/EN) für die Oberfläche
│   ├── llm_service.py      # OpenAI / OpenRouter / eigene Endpunkte
│   ├── main_window.py      # Hauptanwendungsfenster
│   ├── paste_service.py    # Wayland-Clipboard-Integration
│   ├── transcribe.py       # Whisper-Transkription
│   ├── tts_window.py       # Vorlese-Fenster mit Player und Audio-Export
│   ├── tts_cache.py        # Audio-Cache für Vorlesen und Export
│   ├── tts_player.py       # Absatzweise Wiedergabe mit Springen
│   ├── workflows.py        # Workflow-Definitionen
│   └── writing_presets.py  # Text-Aktionen und Migration alter Presets
├── packaging/flatpak/      # Experimenteller Flatpak-MVP-Spike (siehe oben)
├── tests/                  # Test-Suite
└── README.md               # Englische Fassung (diese Datei: README.de.md)
```
</details>

---

## Legal / Impressum & Datenschutz (Original-Projekt)

Dieses Projekt ist ein Linux-Port der macOS-Anwendung "Blitztext". Der Fairness halber und zur korrekten Attribution verweisen wir auf die rechtlichen Angaben des Original-Projekts:

Das Original-Projekt ist ein experimentelles, nicht-kommerzielles Open-Source-Projekt unter der MIT-Lizenz. Die zugehörige Website ([blitztext.de](https://blitztext.de/)) wird betrieben von der Blackboat Internet GmbH:

- Impressum: https://www.blackboat.com/impressum
- Datenschutz / Privacy: https://www.blackboat.com/datenschutz

---

<div align="center">
  <sub>Erstellt mit ❤️ (und ein bisschen KI-Hilfe).</sub>
</div>

### Release-Notizen (v0.9.4): Hilfe und Audio-Import

- Ein Fragezeichen-Knopf im Hauptfenster öffnet einen kurzen Überblick über Funktionen, deine Aufnahme-Taste und die Tastenkürzel.
- Das Vorlesen-Fenster kann Audiodateien importieren, per Knopf oder Drag-and-drop, und lokal in Text umwandeln.

### Release-Notizen (v0.9.3): Transkriptions-Fix

- Die lokale Transkription funktioniert wieder: Installer und Update-Archiv fixieren `av<19`, weil PyAV 19 faster-whisper zerlegt hat. Ein Update über *Einstellungen → Updates* baut die Umgebung mit dieser Vorgabe neu auf.

### Release-Notizen (v0.9.2): Modell-Update

- OpenAI schaltet `gpt-4o-mini` (14.01.2027) und `gpt-4o-transcribe` (26.02.2027) ab: Standard sind jetzt `gpt-6-luna` und `gpt-transcribe`, gespeicherte Auswahl wird migriert, Whisper-Modelle zeigen Größe und Verbrauch.
- Neu seit v0.9.1:

- Neu: Prompt-Generator, Agent starten (nur Kopieren), Diktat-Sammlungen, Befehle-Menü und Einstellungen exportieren/importieren; pro Benutzer läuft nur eine Instanz. Siehe [CHANGELOG.md](CHANGELOG.md).
- Das Hauptfenster behält nach einer Aufnahme den gewählten Modus *Mit KI*, statt zurückzuspringen.
- GUI-Aufnahmen im Modus *Lokal* nutzen nie ein konfiguriertes Cloud-Transkriptions-Backend.
- Beim Wechsel zwischen OpenAI und OpenRouter bleibt das zuletzt genutzte Modell je Anbieter erhalten; veraltete Recorder-Fehler werden nach dem Stoppen gelöscht.
- Compose-Fenster: *Einfügen* schließt das Fenster vor dem Einfügen und behebt damit einen Deadlock und eingefrorenen Fokus.

### Release-Notizen (v0.9.1): Verwerfen, Updater und Cloud-Transkription

Eine laufende Aufnahme lässt sich jetzt mit **Verwerfen** abbrechen (Hauptfenster und Tray-Menü): Das temporäre Audio wird gelöscht, nichts wird transkribiert. Einstellungen → Updates prüft auf neue öffentliche GitHub-Releases und installiert sie ohne Git oder Token. <kbd>Esc</kbd> schließt das Verlaufsfenster und das Diktat-Popup. Die Cloud-Backends `openrouter` und `openai-cloud` stehen in den Einstellungen bereit; siehe Datenschutz-Hinweis bei `backend`.

### Release-Notizen (v0.9.0): Schalter Lokal | Mit KI und sicherere Aufnahme

Das Hauptfenster hat einen sichtbaren Schalter Lokal | Mit KI, schnelle Umschalter für KI-Anbieter und Whisper-Modell sowie ein kleines Einstellungs-Zahnrad. Diktierter Text wird lokal bereinigt (Begriffe zusammenführen, Ersetzungen, Füllwörter, Stottern), bevor er eingefügt oder umgeschrieben wird.

KI-Aufnahmen ohne nutzbaren Schlüssel werden abgelehnt, bevor die Audioaufnahme startet, per Button wie per Hotkey. Das Voice-Routing ins Compose-Fenster funktioniert weiter ohne Schlüssel. Eigene Variablennamen für Schlüssel (nur Namen, nie Schlüsselwerte) bleiben bei Anbieterwechseln und Neustarts erhalten, und ein fehlgeschlagenes Speichern der Config hinterlässt keine Temp-Datei mehr.

# Blitztext Linux · Abnahme des UI-Updates

**Aktueller Stand** · [Kompakte Korrektur mit neuen Bildpaaren und Messwerten](ui-upgrade-compact.md). Dieser Bericht dokumentiert die erste Fassung vor Tims Rückmeldung.

Der [Entwurf](ui-upgrade-plan.md) ist im lokalen Branch `feature/ui-upgrade` umgesetzt. Verglichen werden `2757032` auf `origin/main` nach #96 und #97 und der geprüfte Code bei `e56fd2f`. Die Desktop-Abnahme steht aus.

| Bereitschaft vorher | Bereitschaft nachher | Mit KI nachher |
|---|---|---|
| ![Bisherige Punkte unten rechts](screenshots/ui-upgrade/before/idle.png) | ![Modell wählen und drei Werkzeuge](screenshots/ui-upgrade/after/idle.png) | ![Anbieter und Modell mit Fokus](screenshots/ui-upgrade/after/ai.png) |

Die Auswahl sitzt immer unter „Lokal“ und „Mit KI“. Beschriftung, aktueller Wert und Pfeil bilden ein einziges Klick- und Tab-Ziel. Aktion, Stil und eigene Anweisung bleiben im direkten Zugriff. Das Zahnrad öffnet die vollständigen Einstellungen. Sammel-Diktat hat einen eigenen Schalter. Während der Aufnahme tritt „Verwerfen“ an seine Stelle.

Die lokale Ansicht wächst von 232 × 279 auf **260 × 279** logische Pixel einschließlich Schatten. Das Panel selbst misst 240 × 259. Die KI-Ansicht mit Stil und eigener Anweisung wächst von 232 × 333 auf 260 × 356. Das KI-Popup schrumpft von 248 × 298 auf 248 × 254. Die lokale Auswahl bleibt 248 × 195 groß.

## Befunde

| Stufe | Ergebnis der Prüfung |
|---|---|
| P0 | Kein Datenverlust oder kritischer Ausfall in den geprüften Abläufen beobachtet. |
| P1 | Kein blockierter zentraler Weg in den neun Bedienaufgaben. Aufnahme mit echtem Mikrofon und Wayland stehen noch aus. |
| P2 | Ein sichtbarer Einstieg ersetzt zwei Auslöser. Audioweg und KI-Anbieter sind unterscheidbar. Pegel, Vorschau und Neuaufbereitung haben direkte Rückmeldung. Offen bleibt die Reaktionszeit des echten Audiostroms. |
| P3 | Drei lange Werkzeugtexte müssen auf der schmalen Leiste Platz finden. Bei Noto Sans und den geprüften Skalierungen passen sie. Abweichende Systemschriften, Fensterränder und Bewegungsgefühl am Zielsystem prüfen. |

Die visuelle Einschätzung der Bilder steigt von 78 auf **91/100**. Je 25 Punkte entfallen auf Wiedererkennbarkeit und Hierarchie (24), Auffindbarkeit (23), Zustände und Fokus (22) sowie Lesbarkeit und Gruppierung (22). Abzüge betreffen insbesondere die kleinen Werkzeugbeschriftungen, schmale Fokuslinien und die kurze Verweildauer der Vorschau. Die Einschätzung ersetzt keinen Nutzertest.

## Drei Bildfolgen

Die Zeilen zeigen dieselben Eingaben bei 100 % auf Deutsch. Ein Klick auf eine Grafik öffnet sie in Originalgröße. Auf dem Ausgangsstand gibt es weder Ergebniskarte noch Ersthinweis.

### 1 · Lebendige Aufnahme

| Stand | Still | Leise | Laut | Abklingen |
|---|---|---|---|---|
| Vorher | ![Still](screenshots/ui-upgrade/before/meter-0.png) | ![Leise](screenshots/ui-upgrade/before/meter-1.png) | ![Laut](screenshots/ui-upgrade/before/meter-2.png) | ![Pause](screenshots/ui-upgrade/before/meter-3.png) |
| Nachher | ![Grundbewegung](screenshots/ui-upgrade/after/meter-0.png) | ![Kleiner Ausschlag](screenshots/ui-upgrade/after/meter-1.png) | ![Hoher Ausschlag und Goldring](screenshots/ui-upgrade/after/meter-2.png) | ![Abklingende Wellen](screenshots/ui-upgrade/after/meter-3.png) |

Der vorhandene Recorder startet `parec` und besitzt keinen Audio-Callback in Python. Ein lesender Dateideskriptor auf dieselbe private WAV-Datei liefert über `pread` bis zu 100 ms der jüngsten Mono-PCM16-Daten. Die Schreibposition bleibt erhalten. Der Effektivwert im Bereich −54 bis −9 dBFS steuert die Wellen und den Goldring. Es gibt keine zweite Aufnahme. Fällt die Pegelmessung aus, bleibt die Aufnahme benutzbar.

Die Bildfolge verwendet synthetische PCM-Blöcke mit Amplituden 0, 1050, 11600 und 0 und je sechs manuellen Animationsschritten. Sie belegt die Reaktion des Widgets. Pufferung und Latenz am echten Gerät bleiben offen.

Bei Stille während der Aufnahme atmet der Ring im 3,2-Sekunden-Takt. Beim Öffnen und bei der Rückkehr zur Bereitschaft gibt es **einen** langsamen Atemzug von drei Sekunden. So bleibt der dauerhafte Leerlauf frei von Animationstakten. Bei reduzierter Bewegung bleiben Wellen und Ring statisch. Die beiden Bilder [beim Start](screenshots/ui-upgrade/after/static.png) und [200 ms später](screenshots/ui-upgrade/after/static-200.png) sind bytegleich.

### 2 · Ergebnis für 2,7 Sekunden

| Stand | Verarbeitung | Text verfügbar | Nach Ablauf |
|---|---|---|---|
| Vorher | ![Verarbeitung](screenshots/ui-upgrade/before/working.png) | ![Bereitschaft](screenshots/ui-upgrade/before/delivered.png) | ![Unverändert](screenshots/ui-upgrade/before/expired.png) |
| Nachher | ![Verarbeitung](screenshots/ui-upgrade/after/working.png) | ![Vorschau mit drei Aktionen](screenshots/ui-upgrade/after/delivered.png) | ![Bedienelemente wieder da](screenshots/ui-upgrade/after/expired.png) |

Die Karte belegt den Platz unter dem Status. Mikrofon und Fenstergröße bleiben stabil. Esc, Schließen oder die nächste Aufnahme beenden die Vorschau sofort. Das ausgeblendete Panel öffnet sich dafür nicht. „Kopiert“ kopiert auf Wunsch erneut, auch nach Wiederherstellung der Zwischenablage durch automatisches Einfügen. Bei Übergabe an den offenen Editor steht dort „Im Editor“. „Verlauf“ öffnet die Liste. „Neu aufbereiten“ verwendet den bestehenden Dialog für genau diesen Eintrag und bleibt [bei fehlender Grundlage gesperrt](screenshots/ui-upgrade/after/no-cache.png).

### 3 · Erststart

| Stand | Erstes Öffnen | Nach „Verstanden“ | Erneutes Öffnen mit geladener Konfiguration |
|---|---|---|---|
| Vorher | ![Start](screenshots/ui-upgrade/before/launch.png) | ![Keine Aktion](screenshots/ui-upgrade/before/accepted.png) | ![Neustart](screenshots/ui-upgrade/before/reopened.png) |
| Nachher | ![Hinweis zur Auswahl und zum Import](screenshots/ui-upgrade/after/launch.png) | ![Hinweis geschlossen](screenshots/ui-upgrade/after/accepted.png) | ![Dauerhaft geschlossen](screenshots/ui-upgrade/after/reopened.png) |

Der Hinweis verlängert das lokale Fenster einmalig auf 260 × 403. Die erste Anzeige setzt den einzigen neuen Konfigurationsschlüssel `ui_upgrade_hint_seen`. Eine beschädigte oder migrationsbedürftige Konfiguration wird für den Hinweis nicht überschrieben. In diesem Fall oder bei einem Schreibfehler kann der Hinweis beim nächsten Start wiederkehren.

## Fünf Hebel und Zustandsbelege

Die Vergleichspaare zeigen dieselben Zustände bei 100 %. Der vierte Hebel umfasst auch die gemeinsamen Verläufe, oberen Lichtkanten und Schatten für Panel, Popup und Dialoge.

| Hebel | Zustand oder Änderung | Ausgangsstand | Ergebnis |
|---|---|---|---|
| 1 · Einstiege | Bereitschaft, Mikrofon mit Fokus | [Vorher](screenshots/ui-upgrade/before/idle.png) | [Nachher](screenshots/ui-upgrade/after/idle.png) |
| 1 · Einstiege | KI, Fokus auf der Auswahl | [Vorher](screenshots/ui-upgrade/before/ai.png) | [Nachher](screenshots/ui-upgrade/after/ai.png) |
| 1 · Einstiege | Lokales Modell | [Vorher](screenshots/ui-upgrade/before/options-local.png) | [Nachher](screenshots/ui-upgrade/after/options-local.png) |
| 1 · Einstiege | KI-Anbieter und Modell | [Vorher](screenshots/ui-upgrade/before/options-ai.png) | [Nachher](screenshots/ui-upgrade/after/options-ai.png) |
| 1 · Einstiege | Aktiver Cloud-Audioweg beim Hotkey | [Vorher](screenshots/ui-upgrade/before/cloud.png) | [Nachher](screenshots/ui-upgrade/after/cloud.png) |
| 2 · Schrift und Abstände | Entwurf und Ergebnis, Leserichtung der Pfeile | [Vorher](screenshots/ui-upgrade/before/compose.png) | [Nachher](screenshots/ui-upgrade/after/compose.png) |
| 2 · Schrift und Abstände | Einstellungen für Sprache | [Vorher](screenshots/ui-upgrade/before/settings.png) | [Nachher](screenshots/ui-upgrade/after/settings.png) |
| 2 · Schrift und Abstände | Einstellungen für Text und KI | [Vorher](screenshots/ui-upgrade/before/settings-ai.png) | [Nachher](screenshots/ui-upgrade/after/settings-ai.png) |
| 2 · Schrift und Abstände | Dateireihenfolge und Überschrift | [Vorher](screenshots/ui-upgrade/before/import.png) | [Nachher](screenshots/ui-upgrade/after/import.png) |
| 3 · Zustände und Fokus | Aufnahme, gesperrte Modi und Verwerfen | [Vorher](screenshots/ui-upgrade/before/recording.png) | [Nachher](screenshots/ui-upgrade/after/recording.png) |
| 3 · Zustände und Fokus | Transkription | [Vorher](screenshots/ui-upgrade/before/transcribing.png) | [Nachher](screenshots/ui-upgrade/after/transcribing.png) |
| 3 · Zustände und Fokus | KI-Verarbeitung | [Vorher](screenshots/ui-upgrade/before/rewriting.png) | [Nachher](screenshots/ui-upgrade/after/rewriting.png) |
| 3 · Zustände und Fokus | Fehler mit nächstem Schritt | [Vorher](screenshots/ui-upgrade/before/error.png) | [Nachher](screenshots/ui-upgrade/after/error.png) |
| 4 · Icons und Gruppierung | Verlauf mit Metadaten und Aktionen | [Vorher](screenshots/ui-upgrade/before/history.png) | [Nachher](screenshots/ui-upgrade/after/history.png) |
| 4 · Icons und Gruppierung | Vorlesen mit Stimme und Transport | [Vorher](screenshots/ui-upgrade/before/read-aloud.png) | [Nachher](screenshots/ui-upgrade/after/read-aloud.png) |
| 4 · Icons und Gruppierung | Gemeinsame Kartengestaltung im Popup | [Vorher](screenshots/ui-upgrade/before/options-ai.png) | [Nachher](screenshots/ui-upgrade/after/options-ai.png) |
| 5 · Bewegung | Zeiger über Mikrofon | [Vorher](screenshots/ui-upgrade/before/hover.png) | [Nachher](screenshots/ui-upgrade/after/hover.png) |
| 5 · Bewegung | Gedrücktes Mikrofon | [Vorher](screenshots/ui-upgrade/before/press.png) | [Nachher](screenshots/ui-upgrade/after/press.png) |
| 5 · Bewegung | Reduzierte Bewegung bei Aufnahme | [Vorher](screenshots/ui-upgrade/before/static.png) | [Nachher](screenshots/ui-upgrade/after/static.png) |

[Schmales Vorlesefenster mit Einstellungen](screenshots/ui-upgrade/after/narrow.png) und [Editor mit eigener Anweisung](screenshots/ui-upgrade/after/prompt.png) ergänzen die Vergleichspaare. Das Raster nutzt 4 und 8 Pixel innerhalb der Gruppen. Im Panel bleiben kleine Zwischenräume von 2 Pixeln, der Status bei 12 Pixeln halbfett und die Werkzeugtexte bei 11 Pixeln. Die Zeit nutzt eine Festbreitenschrift.

**Verhalten.** Am Mikrofon steuert `QPropertyAnimation` Hover (90 ms), Loslassen (110 ms), Statusakzent (150 ms) und Aufnahmestart (240 ms). Beim Ausblenden, Minimieren, gemeldeter Verdeckung oder Verlust der Fensteraktivität pausieren Zeichnen und Laufzeitanzeige. Bei Rückkehr wird die Zeit nachgeführt. Damit kann auch ein teilweise sichtbares inaktives Fenster stillstehen. Die Aufnahme läuft weiter. Qt-Vorgaben sowie beim Start erkannte abgeschaltete Animationen von KDE oder GNOME werden berücksichtigt. Im Test wurde die Bewegungsvorgabe direkt gesetzt.

**Geprüfter Tastaturweg.** Mikrofon → Lokal → Mit KI → Auswahlknopf → Aktion → Stil → eigene Anweisung → Sammel-Diktat → Editor → Verlauf → Vorlesen → Einstellungen → Minimieren → Schließen → Mikrofon. Enter aktiviert „Mit KI“ und öffnet am Auswahlknopf das Popup mit Fokus auf dem aktiven Anbieter. Esc schließt es und gibt den Fokus zurück. Enter am Mikrofon startet die gewählte Aktion. Ausgeblendete und gesperrte Elemente entfallen, „Verwerfen“ ersetzt während der Aufnahme den Sammelschalter.

### Skalierung

| Sprache und Skalierung | Modell large-v3-turbo, Zähler 999, Sammel-Diktat aktiv | Eigener KI-Anbieter und Stil |
|---|---|---|
| Deutsch 100 % | [Lokal](screenshots/ui-upgrade/scale/de-1-long.png) | [Mit KI](screenshots/ui-upgrade/scale/de-1-long-ai.png) |
| Deutsch 125 % | [Lokal](screenshots/ui-upgrade/scale/de-1.25-long.png) | [Mit KI](screenshots/ui-upgrade/scale/de-1.25-long-ai.png) |
| Englisch 100 % | [Local](screenshots/ui-upgrade/scale/en-1-long.png) | [With AI](screenshots/ui-upgrade/scale/en-1-long-ai.png) |
| Englisch 125 % | [Local](screenshots/ui-upgrade/scale/en-1.25-long.png) | [With AI](screenshots/ui-upgrade/scale/en-1.25-long-ai.png) |

In den geprüften Ansichten waren keine überlappenden Bedienelemente oder abgeschnittenen Beschriftungen erkennbar. Lange Formulare scrollen, die Vorschau kürzt gezielt auf zwei Zeilen. Der Panel-Fehler zeigt einen festen übersetzten Hinweis. Separate Popup-Aufnahmen belegen den Inhalt, die Position auf dem Desktop bleibt offen.

### Kontrast

Aus relativer sRGB-Leuchtdichte der angegebenen Vorder- und Hintergrundfarben, bei Gold am dunkelsten Verlaufspunkt. Zielwert 4,5:1. Gemessen wurden die Farbpaare des Stylesheets, einschließlich Flächen für Hover und gesperrte Zustände. Kantenglättung, dekorative Schatten und die tatsächliche Bildschirmausgabe sind darin nicht erfasst.

| Element | Vordergrund | Hintergrund | Verhältnis |
|---|---|---|---|
| Text auf Hover | `#f2f1ed` | `#353a40` | 10,15:1 |
| Pfeil und Sekundärtext | `#bab8b1` | `#353a40` | 5,78:1 |
| Metadaten auf Hover / hervorgehobenem Eintrag | `#adb0b3` | `#353a40` / `#373123` | 5,26:1 / 5,93:1 |
| Gesperrte Schrift / Kartenmetadaten | `#adb0b3` | `#202327` / `#2c3035` | 7,24:1 / 6,09:1 |
| Fehler | `#ff9b9b` | `#353a40` | 5,69:1 |
| Aktiver Modus / Hauptaktion | `#1b1608` / `#1b160c` | `#a57c35` | 4,75:1 / 4,74:1 |
| Fokus gegen Hover / aktives Segment / Auswahl | `#f4dda0` | `#353a40` / `#433922` / `#17191c` | 8,57:1 / 8,50:1 / 13,17:1 |
| „Verstanden“ bei Hover | `#f4dda0` | `#524327` | 7,16:1 |
| „Kopiert“ | `#86c99a` | `#20352c` | 6,74:1 |

## Technische Prüfung

Python 3.14.4, Qt 6.11.0, Noto Sans, temporäres Benutzerverzeichnis, keine echte Aufnahme und keine externen Dienste für die Tests. Die Bilder stammen aus Qt-Fensteraufnahmen mit einem temporären Treiber, Testcontroller und den Beispieldaten von `scripts/_make_screenshots.py`. Die Zeitreihe zum Ergebnis verwendet ein Beispiel im Verlauf. Ein zusätzlicher Integrationstest verfolgt einen simulierten Auftrag bis zur Neuaufbereitung.

| Prüfung | Ergebnis |
|---|---|
| `QT_QPA_PLATFORM=offscreen WHISPER_GUI_TESTS=1 .venv/bin/python -m pytest tests/ -q` | 1.137 bestanden in 104,21 s. Ausgangsstand 1.124 bestanden. Bestehende Tests unverändert. |
| UI-Teilmenge mit `QT_SCALE_FACTOR=1` und `1.25` | Je 82 bestanden in den Dateien für UI-Update, Hauptfenster, Moduswechsel und Usability |
| `python -m compileall -q app scripts` und `git diff --check` | Erfolgreich |
| `QT_QPA_PLATFORM=offscreen .venv/bin/python scripts/gui_usability_check.py` | Alle neun Ziele erreicht, keine gemeldeten Widget-Befunde |

| Bedienweg | Klicks | Budget |
|---|---:|---:|
| Aufnahme ab Bereitschaft | 1 | 1 |
| Auswahl öffnen | 1 | 1 |
| Anbieter wechseln ab Lokal | 3 | 3 |
| Aktion bei aktiver KI wechseln | 2 | 2 |
| Stil wechseln ab Lokal | 3 | 3 |
| Mit KI, Start, Stopp | 3 | 3 |
| Modell base → tiny | 3 | 3 |
| Einstellungen | 1 | 1 |
| Verwerfen | 1 | 1 |

### CPU im Leerlauf

Gemessen wurde die Prozesszeit eines sichtbaren, in Ruhe befindlichen `MainWindow(_Recorder())` mit Modell base und angewandtem Theme in der Qt-Offscreen-Ereignisschleife. Nach 4 s Warmlauf folgen drei Intervalle mit je einem 10-s-Einmal-Timer. Anteil eines logischen CPU-Kerns = 100 × Summe der Differenzen von `time.process_time()` geteilt durch die Summe der verstrichenen Sekunden laut `time.monotonic()`.

| Stand | Sekunden | CPU-Zeit | Einzelintervalle in % | Mittel gewichtet |
|---|---:|---:|---|---:|
| Vorher | 30,50091 | 1,06309 ms | 0,00191 / 0,00193 / 0,00670 | 0,00349 % |
| Nachher | 30,00789 | 0,95832 ms | 0,00138 / 0,00061 / 0,00760 | 0,00319 % |

Im Mittel kein gemessener Anstieg. Die Einzelwerte schwanken nahe der Messgrenze. Der Vergleich erfasst den eingeschwungenen Zustand des Panels. Aussagen zum Start, zum gesamten Tray-Dienst und zum Wayland-Compositor sind damit nicht möglich.

## Offene Abnahme auf Wayland

Für den lokalen Test im separaten Worktree erst laufende Arbeiten beenden und benötigte Inhalte des flüchtigen Verlaufs sichern. Den aktiven Dienst für die Dauer des Tests stoppen, um doppelte Hotkeys zu vermeiden. Der Teststart verwendet die normale Benutzerkonfiguration und kann den Hinweis als gesehen markieren.

```bash
cd ~/Projekte/bt-ui-upgrade
systemctl --user stop blitztext-linux
../blitztext-linux/.venv/bin/python -m app.blitztext_linux
```

1. Den Hinweis schließen und das Panel an alle vier Bildschirmränder ziehen. Bei 100 und 125 % das Popup per Maus und Tastatur öffnen, Esc drücken und die Rückkehr des Fokus prüfen. Eine Test-Audiodatei auf das Panel ziehen und den Importdialog schließen.
2. Lokal aufnehmen, erst schweigen, dann leise und laut sprechen. Auf Latenz, Abklingen, Druckgefühl und Puls achten. Das Fenster verdecken, wieder aktivieren, minimieren und zurückholen. Die Laufzeit muss aufholen. Mehrfach zügig starten, stoppen und verwerfen.
3. Ein kurzes Testdiktat abschließen. Vorschau per Esc und mit neuer Aufnahme unterbrechen. Beim nächsten Ergebnis „Neu aufbereiten“ öffnen und den Dialog vor dem Absenden schließen. Beim erneuten Start sollte der Hinweis fehlen.
4. Mit deaktivierten Systemanimationen neu starten. Ring und Wellen müssen stillstehen. Den tatsächlichen Leerlauf auf dem Zielgerät unter gleichen Bedingungen mit der bisherigen Version vergleichen.
5. Die Testinstanz über das Tray beenden und mit `systemctl --user restart blitztext-linux` den regulären Dienst wieder starten.

## Änderungen und Rücknahme

| Commit | Umfang |
|---|---|
| `cb5f109` | Entwurf und erste Ausgangsbilder |
| `87a9c9a` | Gemeinsamer Auswahlknopf und Werkzeugleiste |
| `4f8f661` | Oberflächen, Typografie, Dialoge und Icons |
| `d6ef270` | Bewegung und Sichtbarkeit |
| `5d1c38a` | Lebendige Aufnahme |
| `ca17449` | Ergebniskarte |
| `33b0e91` | Erststart-Hinweis |
| `d9eb4dc` | Fokus, lange Texte und Vorschau |
| `e56fd2f` | Regressionstests und Klickwege |

Geändert wurden `app/audio_recorder.py`, `app/blitztext_linux.py`, `app/compose_window.py`, `app/config.py`, `app/history_panel.py`, `app/i18n.py`, `app/import_dialog.py`, `app/main_window.py`, `app/theme.py`, `app/tts_window.py`, `app/assets/chevron-down.svg` und `scripts/gui_usability_check.py`. Hinzu kommen `tests/test_ui_upgrade.py`, `docs/ui-upgrade-plan.md`, dieser Bericht und die PNGs in `docs/screenshots/ui-upgrade/`. Der letzte Dokumentationscommit enthält den Bericht und die ergänzenden Bilder.

**Rücknahme.** Solange der Branch lokal und ungemergt ist, können Worktree und Branch verworfen werden. Für die Rücknahme mit Historie auf dem sauberen Feature-Branch unmittelbar nach diesem Stand `git revert --no-commit 2757032..HEAD` ausführen, prüfen und die Rücknahme committen. Bei späteren Änderungen das Ende des Bereichs auf den Dokumentationscommit festlegen. Der alte Code ignoriert den eventuellen Hinweismerker.

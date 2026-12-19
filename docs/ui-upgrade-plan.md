# Blitztext Linux · Entwurf für das UI-Update

**Freigegebener Entwurf · [Erste Umsetzung](ui-upgrade-review.md) · [Kompakte Korrektur nach Tims Rückmeldung](ui-upgrade-compact.md) · [Aktueller Stand mit Modellwahl in den Einstellungen](ui-upgrade-slim.md)**

Der Zusatz zur Freigabe erweitert den Entwurf um den Live-Pegel, eine Ergebnisvorschau, den einmaligen Einstiegshinweis mit dem Merker `ui_upgrade_hint_seen` und gemeinsame Tiefenwirkung. Im Folgenden bleibt der ursprüngliche Entwurf zum Vergleich erhalten.

Basis ist `TimInTech/blitztext-linux`, `origin/main` bei `27570324998a8798e6449c59664f429602b1bbcc` mit #96 und #97. Alle Bilder zeigen diesen Stand. Die Skizze und die Zielwerte beschreiben den Vorschlag.

## Entscheidung für das Hauptfenster

Die drei Punkte entfallen. Sie und die Zeile „Lokal · Whisper base“ öffnen heute beide `_show_options_popup`. Selbst nach einem Klick auf die Zeile erscheint das Popup über den drei Punkten. Der sichtbare Zusammenhang fehlt.

**Die Zustandszeile wird zum einzigen Auswahlknopf.** Er sitzt direkt unter „Lokal | Mit KI“, trägt eine dauerhafte Beschriftung, zeigt den aktuellen Wert und hat rechts einen kontrastreichen Pfeil. Die gesamte Fläche reagiert. Unten bekommen die drei Werkzeuge den frei gewordenen Platz.

### Heute

| Lokal | Mit KI und Tastaturfokus | Lokale Auswahl | KI-Auswahl |
|---|---|---|---|
| ![Bereit mit Fokus am Mikrofon](screenshots/ui-upgrade/before/idle.png) | ![KI-Modus mit Fokus auf der Zustandszeile](screenshots/ui-upgrade/before/ai.png) | ![Lokale Modellauswahl](screenshots/ui-upgrade/before/options-local.png) | ![Anbieter, Modell und eigene Anweisung](screenshots/ui-upgrade/before/options-ai.png) |

### Entwurf

Schematisch ab der Statuszeile. Der Rahmen mit Pfeil ist jeweils **ein** Knopf. Beispiel mit lokaler Spracherkennung und optionaler KI-Textbearbeitung.

```text
        ● Bereit  00:00                ● Bereit  00:00
 [  Lokal ✓  |  Mit KI  ]       [  Lokal   | Mit KI ✓ ]
 ┌──────────────────────┐       ┌──────────────────────┐
 │ Modell wählen        │       │ Anbieter & Modell    │
 │Lokal · Whisper base ▾│       │ Cloud · OpenAI      ▾│
 └──────────────────────┘       └──────────────────────┘
                                [ Aktion · Verbessern ▾]
                                [ Stil · Standard     ▾]
                                [ Eigene Anweisung …   ]
 (○─) Sammel-Diktat             (○─) Sammel-Diktat
 [Editor][Verlauf 3][Vorlesen]  [Editor][Verlauf 3][Vorlesen]
```

- **Mikrofon und Status** bleiben zentral. Klick startet oder stoppt. Während der Aufnahme ersetzt „Verwerfen“ den Sammelschalter an derselben Stelle. Es bleibt direkt erreichbar.
- **Lokal | Mit KI** bestimmt den Ablauf des nächsten Klicks. Die letzte KI-Aktion bleibt erhalten. Ein Klick öffnet die Schnellauswahl direkt an der Zustandszeile. Lokal gibt es das Whisper-Modell, mit KI zusätzlich die direkte Anbieterwahl OpenAI oder OpenRouter. „Fertig“, Esc oder Außenklick schließen die Auswahl. Änderungen wirken wie bisher sofort.
- **Aktion und Stil** bleiben direkt im KI-Bereich. Stil und „Eigene Anweisung …“ erscheinen nur bei „Verbessern“. Die Anweisung wandert aus dem Popup als flache Textaktion direkt zum Stil und öffnet denselben Editor mit Fokus im Anweisungsfeld. Stil auswählen und Anweisung bearbeiten bleiben getrennte Aufgaben. Der zusätzliche Platzbedarf in der KI-Ansicht ist das wichtigste Layout-Risiko.
- **Zahnrad** öffnet die vollständigen Einstellungen für Backend, Schlüsselvariablen, eigenen Endpunkt, weitere Modelle, Hotkeys und Vorgaben. Die bisherigen Formularfelder bleiben erhalten. Im Hauptfenster gibt es keinen zweiten Auslöser für die Schnellauswahl.
- **Sammel-Diktat** bleibt ein unabhängiger Schalter mit sichtbarer Position. Einschalten öffnet wie bisher den Verlauf. Die untere Leiste öffnet Editor, Verlauf mit Zähler und Vorlesen. Alle drei erhalten gleich breite Ziele mit Icon und Kurztext.

**Technik und Platz.** `_mode_label` und `_btn_options` können auf denselben sichtbaren `ModeButton` verweisen. Er behält den aktuellen Wert als Buttontext, die zusätzliche Beschriftung gehört zur selben Fläche. Ein Signal, ein Fokusziel, kein unsichtbares Ersatzwidget. Knopf und Werkzeugreihe nutzen dieselben Außenkanten und dieselbe Tastenhöhe. Das passt zu den Geometrie- und Tastaturverträgen in `test_main_window_widget.py`, `test_mode_switch_ui.py` und `test_gui_usability.py`. Ziel für die lokale Ansicht sind höchstens 260 × 282 logische Pixel inklusive Schatten und höchstens 260 Pixel Panelhöhe. Die KI-Ansicht wächst nur für die anwendbaren Felder. Für die Textaktion zuerst Platz in der Stilzeile prüfen, sonst eine kompakte eigene Zeile wie skizziert. Die Breite bleibt in beiden Modi gleich. Die beiden Beschriftungen lauten auf Englisch „Choose model“ und „Provider & model“.

## Befunde und fünf Hebel

**Visuelle Bewertung des Ausgangsstands · 78/100, überarbeiten.** Bewertet wurden vier Bereiche mit je 25 Punkten. Wiedererkennbarkeit und visuelle Hierarchie 22, Auffindbarkeit 17, Zustands- und Fokusdarstellung 18, Lesbarkeit und Gruppierung 21. Das ist eine Einschätzung der Bilder, keine Messung der Bediengeschwindigkeit.

**P0** Kein Datenverlust oder kritischer Ausfall im geprüften Umfang belegt. **P1** Keiner der sieben geprüften Wege war blockiert. Die schlechte Auffindbarkeit bleibt trotz erreichter Klickziele ein P2-Befund. Die Aufwände sind Schätzungen inklusive gezielter Tests.

| Priorität und Hebel | Ist und Wirkung | Geplante Änderung | Aufwand und Risiko |
|---|---|---|---|
| P2 · 1. Einstiege | Doppeltes Popup, unbenannte Punkte, Anweisung weit vom Stil. Eine Modusangabe kann außerdem den falschen Ort der Verarbeitung suggerieren. | Auswahl wie oben bündeln, tatsächlichen Audioweg und KI-Textanbieter getrennt benennen. | 1–1,5 Tage · mittel. Popup an Bildschirmrändern, Hotkey-Wechsel, lange Modellnamen. |
| P2 · 2. Abstände und Schrift | Zwischen Status, Modus und Auswahl fehlen Abstände. In Compose liegen zwei Textflächen eng zusammen. Die Importüberschrift hat dasselbe Gewicht wie die Dateinamen. | 4-Pixel-Raster, 4 innerhalb von Gruppen, 8 dazwischen, 12–16 am Dialogrand. Im kompakten Panel optische Korrekturen um 2 Pixel. Systemschrift beibehalten, 12 px für Werte, 13 px halbfett für Status und Gruppen, 15 px Lesetext, 16 px Dialogtitel. Zeit und Zähler mit gleich breiten Ziffern. | 0,5–1 Tag · mittel. Schriftmetriken und Umbruch bei 125 %. |
| P2 · 3. Zustände und Fokus | Das fokussierte Mikrofon zeichnet keinen Fokus. Hover und Fokus der Zustandszeile sehen gleich aus. Bei Fehler steht nur „Fehler:“ ohne Folgehinweis. | Getrennte visuelle Zustände, verständliche Fehlertexte und feste Statusfläche. Kontraste und Tastaturfolge siehe unten. | 1 Tag · mittel. Eigene Malroutine, QSS-Prioritäten und Fokus nach Popup-Ende. |
| P2 · 4. Icons und Gruppierung | Die Lautsprecherwelle reicht über die 18-px-Zeichenfläche hinaus. In Compose zeigt „Zurück“ nach rechts. Der Verlauf stellt Kopieren und Löschen auf engem Raum nebeneinander. | Linienicons auf gemeinsames Koordinatensystem skalieren, Pfeile korrigieren, Nebendialoge nach Aufgaben gliedern. | 1 Tag · gering bis mittel. Kleine Trefferflächen, dreistelliger Zähler, schmale Fenster. |
| P3 · 5. Bewegungsqualität | Druck verändert den Schatten abrupt. Der 40-ms-Timer für Wellen und Ring hängt am Modus und kann nach dem Ausblenden weiterlaufen. | Kurze, unterbrechbare Übergänge und ein kurzer Aufnahme-Puls. Animationslaufzeit an Sichtbarkeit koppeln. | 0,5–1 Tag · mittel. Verdeckung und Systemvorgaben unterscheiden sich je Desktop. |

### Audioweg eindeutig anzeigen

Der lokale Mausklick bleibt lokal. Beim Hotkey für `TRANSCRIPTION` und bei KI-Abläufen kann das konfigurierte Backend jedoch `openai-cloud` oder `openrouter` sein. Aktuell fasst `_refresh_mode_summary` alle Abläufe ohne KI als lokal zusammen. Auch der KI-Tooltip verspricht lokale Spracherkennung. Beleg im Code sind `gui_toggle_recording` und `_stop_recording_and_process` in `app/blitztext_linux.py` sowie `tests/test_local_recording_privacy.py`.

Für einen aktiven Cloud-Audioweg „Audio · Cloud“ mit Anbieter ausweisen und keine lokale Auswahl als aktiv markieren. Im KI-Modus den Anbieter für Text separat kennzeichnen. Im Popup die Wirkung der lokalen Modellwahl präzisieren. Nach dem Hotkey erscheint wieder die vorherige Auswahl. Nur die Anzeige folgt dem bestehenden Routing. Schlüsselprüfung, Rücksetzung bei abgelehntem Wechsel und Download-Bestätigung bleiben erhalten.

### Aufnahme, Status und Bewegung

| Aufnahme · 00:04 | Transkription | KI-Verarbeitung | Fehler in Ruhe |
|---|---|---|---|
| ![Aufnahme mit Verwerfen](screenshots/ui-upgrade/before/recording.png) | ![Transkription mit Ring](screenshots/ui-upgrade/before/transcribing.png) | ![KI verarbeitet Text](screenshots/ui-upgrade/before/rewriting.png) | ![Fehler ohne Erläuterung](screenshots/ui-upgrade/before/error.png) |

- **Ruhe, Hover, Druck, Fokus.** Das goldene Blitzmikrofon bleibt der Blickfang. Hover hellt nur die Fläche auf. Druck senkt den Schatten sofort ab. Ein durchgehender, zwei Pixel breiter Fokusrahmen bleibt auch bei Hover und Auswahl erkennbar. Am Mikrofon liegt er innerhalb des Außenrings. Auf Gold erhält er eine dunkle Kontur. Keine Größenänderung beim Fokussieren.
- **Aktiv, gesperrt, Laden.** Auswahl mit Markierung und Gold, Sammelschalter zusätzlich mit Position. Gesperrte Werte bleiben lesbar, ohne Hover-Reaktion. Die Aufnahme zeigt Wellen und Laufzeit. Beim Verarbeiten ersetzt der Ring die Wellen, der Text benennt die Phase. Keine erfundenen Prozentwerte. Die Freigaben der Bedienelemente bleiben erhalten.
- **Fehler.** Warnsymbol und lokalisierter nächster Schritt, etwa „Fehler · Im Tray prüfen“ bei Rückkehr in Ruhe. Läuft die Aufnahme noch, bleiben Aufnahmehinweis und Stopp erkennbar. Keine ungefilterten Fehlermeldungen, Dateipfade oder Inhalte im Panel. Zugängliche Namen für Start, Stopp und Verarbeitung in beiden Sprachen.
- **Zeitverhalten.** `QPropertyAnimation` auf gezeichnete Eigenschaften wie Schattenversatz und Akzentstärke. 90 ms für Hover, 110 ms für das Lösen, 150 ms für den Statusakzent, einmalig 240 ms für den Startpuls. Bei Unterbrechung ab aktuellem Wert weiterlaufen. Text, Fokus, Klick und Hotkey wirken sofort. Vorhandene Wellen und Ring bleiben die einzigen fortlaufenden Bewegungen im Panel.
- **Ruhe im Hintergrund.** Bei Hide, Minimierung oder fehlender Exposition Animationen und Zeichentimer stoppen. Bei unzuverlässiger Verdeckungsmeldung im inaktiven Fenster statische Anzeige vorsehen. Nach Rückkehr aktuelle Phase und Zeit aus dem Zustand anzeigen. Bei gemeldeter reduzierter Bewegung oder deaktivierten Qt-Animationen statische Wellen und Ring ohne Übergänge verwenden. Keine neue Konfigurationsoption. Aufnahme, Verarbeitung und Zeitmessung laufen unabhängig weiter.

### Kontrast und Tastatur

Berechnet aus sRGB-Werten in `app/theme.py` und `app/assets/chevron-down.svg` mit relativer Leuchtdichte. Die rechte Spalte beschreibt Farbpaare für Phase 2. Die tatsächliche Darstellung einschließlich Verläufen, Transparenzen und deaktivierten Icons ist dann erneut zu messen. Mindestziel 4,5:1 für Schrift, informative Icons und Fokus.

| Verwendung | Ist | Ziel |
|---|---|---|
| Pfeil auf Auswahlfläche `#353a40` | `#9ba2ab` · 4,45:1 | `#bab8b1` · 5,78:1 |
| Metadaten auf hervorgehobenem Verlaufseintrag `#373123` | `#8e8d88` · 3,88:1 | `#bab8b1` · 6,51:1 |
| Dunkles Icon am dunkelsten Goldstopp `#a57c35` | `#2b210e` · 4,17:1 | `#1b1608` · 4,75:1, sofern Goldfläche verwendet wird |
| Fehlertext auf Hover `#353a40` | `#e88787` · 4,50:1 | `#ff9b9b` · 5,69:1 |
| Fokus auf `#353a40` | uneinheitlich | `#f4dda0` · 8,57:1 |

**Tab-Pfad ab Mikrofon** → Lokal → Mit KI → Auswahlknopf → Aktion → Stil → eigene Anweisung → Sammel-Diktat oder Verwerfen → Editor → Verlauf → Vorlesen → Zahnrad → Minimieren → Schließen → Mikrofon. Shift+Tab führt zurück. Unsichtbare und gesperrte Ziele entfallen. Enter oder Leertaste aktiviert den fokussierten Knopf. Im Popup beginnt der Fokus beim aktiven Anbieter oder dem Modell, danach folgen die weiteren sichtbaren Optionen und „Fertig“. Pfeiltasten bedienen die Auswahl. Esc schließt zuerst eine offene Liste, dann das Popup mit Fokusrückgabe. Leertaste schaltet Sammel-Diktat. Bestehende Editor- und Player-Tasten bleiben erhalten.

### Nebendialoge

| Vorher in Originalgröße | Ziel für Phase 2 |
|---|---|
| [Vorlesen · 720 × 580](screenshots/ui-upgrade/before/read-aloud.png) | Die eingeklappte Zusammenfassung zeigt beim Öffnen bereits die gewählte Stimme. Heute wird sie vor der Stimmenliste aufgebaut. Transport, Zeitachse und Export klar trennen, Lesefläche erhalten. Unter 640 px den bestehenden Zeilenwechsel prüfen. |
| [Verlauf · 420 × 500](screenshots/ui-upgrade/before/history.png) | Vorschau vor Metadaten betonen, Sperrgrund lesbar halten. Kopieren und Löschen mit klar getrennten Zielen und zugänglichen Namen. Auch leeren Verlauf, Zusammenführen und Löschbestätigung prüfen. |
| [Editor · 620 × 400](screenshots/ui-upgrade/before/compose.png) | Entwurf und Ergebnis an einer Oberkante ausrichten. Variantenpfeile in Leserichtung, eigener Platz für lange Statusmeldungen. Tonfall, eigene Anweisung und Signatur dürfen keine Textfläche verdrängen. |
| [Spracherkennung](screenshots/ui-upgrade/before/settings.png) und [Text & KI](screenshots/ui-upgrade/before/settings-ai.png) · je 520 × 430 | Einheitliche Feldkanten und klare Abstände zwischen Anbieter, Zugang und Textvorgaben. Vier Reiter, vertikales Scrollen und feste Fußzeile beibehalten. Warnungen und Hilfen umbrechen. |
| [Import · 510 × 420](screenshots/ui-upgrade/before/import.png) | Dateireihenfolge, Verschieben und Ergebnis als Gruppen lesbar machen. Fortschritt und übersprungene Dateien klar benennen. Lange Namen und Warnungen zugänglich halten. |

## Nachweis und Abnahme

**Vorher.** 14 unveränderte Qt-Fensteraufnahmen im [Bildordner](screenshots/ui-upgrade/before/). Deutsch, 100 %, Qt 6.11.0, Noto Sans, Offscreen-Fläche 800 × 800. Lokal 232 × 279, KI 232 × 333, Popups 248 × 195 und 248 × 298. Separat aufgenommene Popups belegen ihren Inhalt, keine Desktop-Position.

Ein temporärer Treiber nutzte die Aufnahmehelfer und Beispieltexte von `scripts/_make_screenshots.py` und den Testcontroller von `scripts/gui_usability_check.py`. Temporäre Konfiguration, Modell base, drei Beispieleinträge, Standardstil, simulierte Piper-Stimme und leere Importdateien. Aufnahmephase 0,35, Verarbeitungsphase 0,25. Für den Verlauf wurde der Cache als nicht verfügbar simuliert. Fehler und Verarbeitung über `update_state` gesetzt. Kein echter Dienstaufruf. Für die Vergleichsbilder dieselben Daten verwenden. Tab von „Mit KI“ zum Knopf, Enter, Esc und Fokusrückgabe wurden offscreen beobachtet. Das ist nur ein Ausschnitt des vorgesehenen Tastaturpfads.

**Ausgangsprüfung.** 1.124 Tests bestanden. `python -m compileall -q app scripts` erfolgreich. Das Usability-Skript erreichte alle sieben Ziele ohne gemeldeten Widget-Befund. Die Zählung simuliert einen Teil der Bedienung. Sie prüft weder Auffindbarkeit noch die Sichtbarkeit eines gezeichneten Fokus.

| Klickweg | Heute | Budget nach Änderung |
|---|---:|---:|
| Aufnahme ab Bereitschaft | 1 | 1 |
| Schnellauswahl ab Hauptfenster | 1 | 1, Beschriftung ohne Hover |
| Anbieter ab Lokal | 3 | ≤ 3 |
| Aktion bei aktiver KI | 2 | ≤ 2 |
| Stil ab Lokal / Modellwechsel base → tiny | je 3 | je ≤ 3 |
| Mit KI → Start → Stopp | 3 | ≤ 3 |
| Einstellungen / Aufnahme verwerfen | je 1 | je 1 |

**Nach Freigabe.** Kleine Commits je Hebel. Bestehende Tests unverändert lassen. Neue Tests für reale Maus- und Tastaturwege, Zustandswechsel, Kontraste, lokale und Cloud-Anzeigen, ausgeblendete Animationen sowie lange deutsche und englische Werte. Am Ende gebündelt die Vollsuite mit `QT_QPA_PLATFORM=offscreen WHISPER_GUI_TESTS=1 .venv/bin/python -m pytest tests/ -q`, Compilecheck, `git diff --check` und `scripts/gui_usability_check.py` ausführen. Für jeden Hebel Vergleichsbilder gleicher Zustände und Maßstäbe erstellen. Beide Sprachen bei 100 % und 125 % einschließlich „large-v3-turbo“, eigenem Endpunkt, 999 Einträgen und langen Fehlertexten prüfen. Befunde P0 bis P3 mit Belegen berichten.

**Offene Abnahme für Tim nach Umsetzung.** Auf Wayland das Fenster an alle vier Bildschirmränder ziehen, Skalierung wechseln und die Auswahl mit Maus und Tastatur öffnen und schließen. Auf Position, abgeschnittene Texte und Fokusrückgabe achten. Mehrmals rasch starten, stoppen, verwerfen, ins Tray ausblenden und wieder öffnen. Druckgefühl, Puls und Statuswechsel auch mit reduzierter Bewegung beurteilen.

**Unverändert bleiben** Anthrazit und Gold, Blitzmikrofon, kompaktes rahmenloses Fenster, Tray, Hotkeys, Funktionen, Konfigurationsschlüssel, Datenwege, Einwilligungen, Audio-Cache und gemeinsamer Wiedergabe- und Exportpfad. Neue UI-Texte ausschließlich über `app/i18n.py` in Deutsch und Englisch. Keine neuen Abhängigkeiten oder Netzwerkziele. Kein Push, PR oder Merge.

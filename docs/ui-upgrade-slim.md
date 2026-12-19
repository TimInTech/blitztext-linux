# Blitztext Linux · Modelle und Anbieter in den Einstellungen

Vergleich von `ac35581` mit `10ded25` auf `feature/ui-upgrade`. Der Rebase auf `origin/main` bei `9d59a77` enthält den Cache-Fix für faster-whisper. `94365ed` ist der Stand direkt vor dieser Änderung nach dem Rebase.

## Hauptfenster

Alle Maße sind logische Qt-Pixel einschließlich Schatten. Die Bilder zeigen echte Qt-Widgets mit synthetischen Testdaten, Noto Sans und 100 % Skalierung. Die Aufnahme nutzt sechs Animationsschritte bei einem simulierten Eingangspegel von 0,85.

| Ansicht | Vorher | Nachher |
|---|---|---|
| Ruhe | ![Lokal mit Auswahlzeile](screenshots/ui-upgrade/slim/before/idle.png) | ![Lokal mit Monitor](screenshots/ui-upgrade/slim/de-1/idle.png) |
| Mit KI | ![KI mit Anbieterzeile](screenshots/ui-upgrade/slim/before/ai.png) | ![Aktion und Stil bei lokaler Spracherkennung](screenshots/ui-upgrade/slim/de-1/ai.png) |
| Aufnahme | ![Aufnahme mit Modellknopf](screenshots/ui-upgrade/slim/before/recording.png) | ![Aufnahme mit Verwerfen](screenshots/ui-upgrade/slim/de-1/recording.png) |
| Transkriptions-Hotkey | ![Cloud-Audio in der Auswahlzeile](screenshots/ui-upgrade/slim/before/hotkey.png) | ![Wolke und OpenRouter anstelle des Schalters](screenshots/ui-upgrade/slim/de-1/hotkey.png) |
| Erststart | ![Alter Hinweis zur Auswahlzeile](screenshots/ui-upgrade/slim/before/launch.png) | ![Fehlendes Modell und Direkteinstieg](screenshots/ui-upgrade/slim/de-1/launch.png) |

**Ruhe und Aufnahme** schrumpfen von 260 × 270 auf **232 × 243**, **Mit KI** von 260 × 298 auf **232 × 275**. Das Symbol am Schalter zeigt den Weg des Audios. Der Tooltip nennt Backend und Modell, bei KI zusätzlich den Textanbieter. Ein lokaler Mausklick nutzt auch bei konfiguriertem Cloud-Backend die lokale Erkennung. Beim Transkriptions-Hotkey ersetzt der Cloud-Hinweis die beiden Segmente bis zur Rückkehr in den Ruhezustand.

Die Tab-Taste führt vom Mikrofon über Lokal, Mit KI, gegebenenfalls Aktion und Stil zu Editor, Verlauf, Vorlesen, Sammeln oder Verwerfen, Einstellungen, Minimieren und Schließen. Die eigene Anweisung bleibt der letzte Eintrag im Stilmenü. Die [Ergebnisvorschau](screenshots/ui-upgrade/slim/de-1/result.png) und der Einstiegshinweis belegen vorübergehend den Platz der Bedienelemente unter dem Mikrofon.

## Einstellungen und Erststart

| Reiter | Vorher | Nachher |
|---|---|---|
| Spracherkennung | ![Modell im Dropdown](screenshots/ui-upgrade/slim/before/speech.png) | ![Backend, Audioweg, acht Modelle und Sprache](screenshots/ui-upgrade/slim/de-1/speech.png) |
| Text & KI | ![Anbieter am unteren Rand](screenshots/ui-upgrade/slim/before/text.png) | ![Anbieter, Modell, Endpunkt, Schlüsselvariable und Test](screenshots/ui-upgrade/slim/de-1/text.png) |

Für ein anderes Whisper-Modell außer tiny und base zeigt die Fußzeile die [Download-Warnung mit eigener Bestätigung](screenshots/ui-upgrade/slim/de-1/download.png). Ein gewöhnliches Speichern reicht dann nicht aus. Bei fehlendem Anbieterschlüssel springt die Auswahl zurück. Der Verbindungstest nutzt nur auf ausdrücklichen Klick den vorhandenen Chat-Aufruf mit festem Testtext. Er sendet weder Diktate noch eigene Anweisungen. Es können Kosten beim Anbieter entstehen.

Der einmalige Hinweis verwendet weiterhin `ui_upgrade_hint_seen`. Bei mehreren fehlenden Voraussetzungen zeigt er zuerst einen [fehlenden Cloud-Audioschlüssel](screenshots/ui-upgrade/slim/de-1/cloud.png), dann ein fehlendes lokales Modell, sonst einen [fehlenden KI-Schlüssel](screenshots/ui-upgrade/slim/de-1/key.png). Die ersten beiden Fälle öffnen „Spracherkennung“, der dritte „Text & KI“. Die Modellprüfung sucht nur nach Dateien an den bekannten Cache-Orten. Sie lädt kein Modell und prüft keine Dateiintegrität. Bei vollständiger Einrichtung bleibt der [Hinweis zum Ziehen von Audiodateien](screenshots/ui-upgrade/slim/de-1/ready.png). Schließen funktioniert über das Kreuz oder Esc.

## Sichtprüfung und Bedienwege

Qt 6.11.1, Python 3.14.4, Offscreen. Die Reihen zeigen die gleiche Auswahl an Ansichten. Bei 125 % sind die PNGs in Ruhe 290 × 304 und mit KI 290 × 344 Geräte-Pixel groß.

| Sprache und Skalierung | Hauptfenster | Einstellungen |
|---|---|---|
| DE 100 % | [Ruhe](screenshots/ui-upgrade/slim/de-1/idle.png) · [KI](screenshots/ui-upgrade/slim/de-1/ai.png) · [Aufnahme](screenshots/ui-upgrade/slim/de-1/recording.png) · [Hotkey](screenshots/ui-upgrade/slim/de-1/hotkey.png) · [Erststart](screenshots/ui-upgrade/slim/de-1/launch.png) | [Sprache](screenshots/ui-upgrade/slim/de-1/speech.png) · [Text & KI](screenshots/ui-upgrade/slim/de-1/text.png) |
| DE 125 % | [Ruhe](screenshots/ui-upgrade/slim/de-1.25/idle.png) · [KI](screenshots/ui-upgrade/slim/de-1.25/ai.png) · [Aufnahme](screenshots/ui-upgrade/slim/de-1.25/recording.png) · [Hotkey](screenshots/ui-upgrade/slim/de-1.25/hotkey.png) · [Erststart](screenshots/ui-upgrade/slim/de-1.25/launch.png) | [Sprache](screenshots/ui-upgrade/slim/de-1.25/speech.png) · [Text & KI](screenshots/ui-upgrade/slim/de-1.25/text.png) |
| EN 100 % | [Ruhe](screenshots/ui-upgrade/slim/en-1/idle.png) · [KI](screenshots/ui-upgrade/slim/en-1/ai.png) · [Aufnahme](screenshots/ui-upgrade/slim/en-1/recording.png) · [Hotkey](screenshots/ui-upgrade/slim/en-1/hotkey.png) · [Erststart](screenshots/ui-upgrade/slim/en-1/launch.png) | [Sprache](screenshots/ui-upgrade/slim/en-1/speech.png) · [Text & KI](screenshots/ui-upgrade/slim/en-1/text.png) |
| EN 125 % | [Ruhe](screenshots/ui-upgrade/slim/en-1.25/idle.png) · [KI](screenshots/ui-upgrade/slim/en-1.25/ai.png) · [Aufnahme](screenshots/ui-upgrade/slim/en-1.25/recording.png) · [Hotkey](screenshots/ui-upgrade/slim/en-1.25/hotkey.png) · [Erststart](screenshots/ui-upgrade/slim/en-1.25/launch.png) | [Sprache](screenshots/ui-upgrade/slim/en-1.25/speech.png) · [Text & KI](screenshots/ui-upgrade/slim/en-1.25/text.png) |

| Aufgabe | Vorher | Nachher | Grund |
|---|---:|---:|---|
| Aufnahme starten | 1 | 1 | Mikrofon bleibt direkt erreichbar |
| Aktion bei aktiver KI wechseln | 2 | 2 | Liste öffnen und Eintrag wählen |
| Stil ab Lokal wählen | 3 | 3 | Mit KI und zwei Klicks im Stilmenü |
| Whisper base → tiny | 3 | 3 | Zahnrad, Modell, Speichern |
| Whisper base → large-v3-turbo | 4 einschließlich Rückfrage | 3 | Die ausdrückliche Bestätigung speichert die Auswahl |
| Anbieter ab Lokal wechseln | 3 | 5 | Zahnrad, Text & KI, Liste öffnen, Anbieter auswählen, Speichern |

Die alten Werte stammen aus der [vorigen Prüfung](ui-upgrade-compact.md) und dem früheren Bedienweg. Der neue Treiber klickt sichtbare Steuerelemente mit QtTest an. Ein Testcontroller simuliert die Aufnahme. Der echte Einstellungsdialog schreibt in temporäre Verzeichnisse. Die Prüfung umfasst keine echten Schlüssel, Modell-Downloads, Mikrofonaufnahmen oder Anbieteranfragen.

- Im gebündelten Testlauf bestanden 1.145 Tests in 117,26 s. Nach der Sichtprüfung wurden Abstände, Tab-Reihenfolge und Formularanordnung korrigiert und drei einzelne URL-Tests zu einem Dialogablauf zusammengeführt. Anschließend bestanden alle 444 Tests der betroffenen Dateien.
- Je 119 UI-Tests bestanden in allen sechs Kombinationen aus Noto Sans, DejaVu Sans, Liberation Sans und 100 % oder 125 %. Bei beiden Skalierungen erreichte das Usability-Skript alle zehn Ziele ohne Widget-Befund. Compilecheck und Diff-Prüfung bestanden.
- **P0 und P1** – Keine entsprechenden Ausfälle in diesen Prüfungen beobachtet.
- **P2** – Der seltene Anbieterwechsel kostet zwei zusätzliche Klicks. Die drei vorgegebenen Klickbudgets für Modell, Aktion und Aufnahme sind erfüllt.
- **P3** – [Bei DejaVu Sans und 125 %](screenshots/ui-upgrade/slim/dejavu-125.png) nutzt „Sammeln“ die verfügbare Breite fast vollständig. Keine sichtbare Kürzung im geprüften Bild.

**Visuelle Einschätzung für die Offscreen-Bilder** – PASS, 93/100. Bewertet wurden Hierarchie (24/25), Auffindbarkeit (23/25), Zustände und Fokus (23/25) und Platz für Texte (23/25). Die Bewertung ist subjektiv.

**Offen für Tim auf Wayland** – Beide Skalierungen und den Wechsel zwischen Monitoren prüfen. Am Bildschirmrand das Stilmenü öffnen, die eigene Anweisung wählen und den Fokus nach der Rückkehr prüfen. Tooltip, Aufnahmepegel, Cloud-Hotkey und Rückkehr zur vorherigen Auswahl mit echten Desktop-Ereignissen beurteilen. Das Offscreen-Plugin unterstützt weder globale Tastaturübernahme noch zuverlässiges Anheben von Fenstern.

**Rollback** – Auf einem sauberen Arbeitsbaum unmittelbar nach dieser Runde mit `git revert --no-commit 94365ed..HEAD` zurücknehmen, prüfen und die Rücknahme committen. Bei späteren Änderungen statt HEAD den Dokumentationscommit dieser Runde als oberen Endpunkt verwenden. Das lässt die älteren UI-Commits und den Cache-Fix auf dem Branch.

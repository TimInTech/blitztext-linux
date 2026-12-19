# Blitztext Linux · Kompakte Fassung nach Tims Rückmeldung

Verglichen werden die erste Fassung des Updates bei `1917e3c` und die Korrektur bei `23fd9e7` auf `feature/ui-upgrade`. Alle Paare zeigen die gleichen Qt-Zustände in deutscher Sprache bei 100 % mit Noto Sans und synthetischen Testdaten. Die Bilddateien sind in Originalgröße verlinkt.

| Ansicht | Erste Fassung | Korrektur |
|---|---|---|
| Lokal | ![Lokal zuvor](screenshots/ui-upgrade/after/idle.png) | ![Lokal mit größerem Mikrofon](screenshots/ui-upgrade/compact/idle.png) |
| Mit KI | ![KI zuvor](screenshots/ui-upgrade/after/ai.png) | ![KI mit Aktion und Stil in einer Reihe](screenshots/ui-upgrade/compact/ai.png) |

**Lokal 260 × 270 px, mit KI 260 × 298 px.** Inklusive Schatten spart die KI-Ansicht 58 logische Pixel in der Höhe. Status und Zeit stehen in der Kopfzeile. Bei Aufnahme, Verarbeitung oder Fehler weicht der Titel der Statusmeldung. Der Mikrofonknopf wächst von 80 auf 92 Pixel Durchmesser. Eine feine innere Kante und ein weicher Goldschein bleiben auch in Ruhe sichtbar.

Unter dem Mikrofon folgen Modus, Auswahl, gegebenenfalls die KI-Zeile und die Werkzeuge. Der [einmalige Ersthinweis](screenshots/ui-upgrade/compact/launch.png) belegt in der lokalen Ansicht die freie vierte Zeile und erhöht dort die Höhe vorübergehend auf 310 px. Beim Wechsel zu KI verschwindet er.

| Fokus am Editor und Hover auf Vorlesen | Stil-Menü | Breitere Schrift bei 125 % |
|---|---|---|
| ![Fokus und Hover](screenshots/ui-upgrade/compact/tool-focus.png) | ![Eigene Anweisung als letzter Eintrag](screenshots/ui-upgrade/compact/style-menu.png) | ![DejaVu Sans mit eigenem Endpunkt und Zähler 999](screenshots/ui-upgrade/compact/dejavu-ai.png) |

- Editor, Verlauf und Vorlesen haben 36 × 36, 48 × 36 und 36 × 36 Pixel große Ziele. Der Zählerpunkt erscheint ab einem Eintrag. Tooltip und zugänglicher Name enthalten die Anzahl. „Sammeln“ steht rechts und wechselt während einer Aufnahme zu „Verwerfen“.
- Die einzeilige Auswahl zeigt links ein Monitor- oder Cloud-Symbol und rechts einen Pfeil. Bei langen lokalen Modellnamen kann „Whisper“ zugunsten der Modellkennung entfallen. Der vollständige Wert bleibt im Tooltip und im zugänglichen Namen erhalten.
- Aktion und Stil teilen sich eine Zeile. „Eigener Stil“ wendet die gespeicherte Anweisung an. „Eigene Anweisung …“ öffnet den Editor, ohne den aktiven Stil vor dem Speichern zu ändern. Bei Aktionen ohne Stil nutzt die Aktion die ganze Breite.
- **Tab** führt vom Mikrofon über Lokal, Mit KI, Auswahl, Aktion, Stil, Editor, Verlauf, Vorlesen und Sammeln zu Einstellungen, Minimieren und Schließen. Die Auswahl öffnet mit Enter und schließt mit Esc. Im Stilfeld führt Alt+↓, Ende, Enter zum Anweisungseditor.

## Aufnahme

Jeweils 100 ms synthetisches PCM mit den Amplituden 0, 1050, 11600 und 0. Sechs manuelle Animationsschritte pro Bild zeigen den zeitlichen Verlauf. Die zweite Ruhephase zeigt das Abklingen nach der lauten Probe.

| Stand | Still | Leise | Laut | Abklingen |
|---|---|---|---|---|
| Zuvor | ![Still](screenshots/ui-upgrade/after/meter-0.png) | ![Leise](screenshots/ui-upgrade/after/meter-1.png) | ![Laut](screenshots/ui-upgrade/after/meter-2.png) | ![Pause](screenshots/ui-upgrade/after/meter-3.png) |
| Korrektur | ![Still](screenshots/ui-upgrade/compact/meter-0.png) | ![Leise](screenshots/ui-upgrade/compact/meter-1.png) | ![Laut](screenshots/ui-upgrade/compact/meter-2.png) | ![Pause](screenshots/ui-upgrade/compact/meter-3.png) |

## Verarbeitung und Ergebniskarte

| Zustand | Erste Fassung | Korrektur |
|---|---|---|
| Transkription | ![Transkription zuvor](screenshots/ui-upgrade/after/transcribing.png) | ![Transkription jetzt](screenshots/ui-upgrade/compact/transcribing.png) |
| KI-Verarbeitung | ![KI-Verarbeitung zuvor](screenshots/ui-upgrade/after/rewriting.png) | ![KI-Verarbeitung jetzt](screenshots/ui-upgrade/compact/rewriting.png) |
| Vorschau | ![Ergebniskarte zuvor](screenshots/ui-upgrade/after/delivered.png) | ![Ergebniskarte jetzt](screenshots/ui-upgrade/compact/delivered.png) |
| Nach Ablauf | ![Rückkehr zuvor](screenshots/ui-upgrade/after/expired.png) | ![Rückkehr jetzt](screenshots/ui-upgrade/compact/expired.png) |

## Schrift und Skalierung

| Sprache | 100 % | 125 % |
|---|---|---|
| Deutsch | [Lokal](screenshots/ui-upgrade/compact/de-1-long.png) · [KI](screenshots/ui-upgrade/compact/de-1-long-ai.png) | [Lokal](screenshots/ui-upgrade/compact/de-1.25-long.png) · [KI](screenshots/ui-upgrade/compact/de-1.25-long-ai.png) |
| Englisch | [Local](screenshots/ui-upgrade/compact/en-1-long.png) · [AI](screenshots/ui-upgrade/compact/en-1-long-ai.png) | [Local](screenshots/ui-upgrade/compact/en-1.25-long.png) · [AI](screenshots/ui-upgrade/compact/en-1.25-long-ai.png) |

Die Größen blieben mit Noto Sans, Liberation Sans und DejaVu Sans stabil. Der Verlaufstest prüft die tatsächliche Zählerfläche und die Position bei einem Wechsel von 999 auf 0. Der Test für lange Werte berücksichtigt die für Pfeile reservierte Fläche und bis zu zwei Pixel Rundung. Der Wellentest setzt das App-Theme explizit und unterscheidet den transparenten Goldschein über die Deckkraft von den Wellen. Die Zahl der erforderlichen Wellenpixel bleibt gleich.

**Kontraste** aus relativer sRGB-Leuchtdichte. Werkzeugsymbol und Fokus `#f4dda0` auf Hover `#433922` ergeben 8,50:1, auf der hellsten Werkzeugfläche `#2c3035` 9,93:1. Die Ziffern `#17191c` auf `#e6c878` erreichen 10,82:1. Titel und Status auf dem hellsten Panelstopp `#383b40` erreichen 5,66:1 und 9,95:1.

**Leerlauf.** Derselbe Offscreen-Aufbau wie im [ersten Bericht](ui-upgrade-review.md), je ein Prozess pro Version, 4 Sekunden Warmlauf und drei Messintervalle. Über je 30,503 s verstrichene Zeit lagen die CPU-Zeiten bei 0,745 ms für `1917e3c` und 0,462 ms für die Korrektur. Das entspricht 0,00244 % und 0,00152 % eines Kerns. Kein gemessener mittlerer Anstieg. Die Werte liegen nahe der Messgrenze und umfassen nur das ruhende Panel.

## Prüfung und Grenzen

- Die vollständige Offscreen-Suite mit Python 3.14.4 bestand mit 1.140 Tests in 112,71 s. Bei 125 % bestanden die 148 Tests für Hauptfenster, Moduswechsel, UI-Update, Usability und Stilmenü. Die gezielte Schriftprüfung bestand mit je sieben Tests in allen sechs Kombinationen aus Schrift und Skalierung.
- Compilecheck und Diff-Prüfung waren erfolgreich. Das Usability-Skript erreichte alle neun Ziele ohne Widget-Befund. Start und Auswahl erfordern je einen Klick, Anbieterwechsel drei und Aktionswechsel zwei.
- Der Test für den Audiopegel öffnet die feste Konstante `_TEST_WAV` über den Verzeichnisdeskriptor des privaten Testauftrags. Diese Änderung liegt in `6558a5b`. CodeQL war lokal nicht installiert. Die GitHub-Prüfung und die übrigen Python-Versionen stehen aus.

**P0 und P1** Keine entsprechenden Ausfälle im geprüften Umfang. **P2** Der KI-Modus hat höchstens vier Zeilen unter dem Mikrofon. Die früheren Breitenfehler ließen sich nach der Korrektur mit den drei geprüften Schriften nicht mehr auslösen. **P3** Der Platz rechts vom Sammelschalter ist bei DejaVu Sans knapp. Die [Wayland-Abnahme](ui-upgrade-review.md#offene-abnahme-auf-wayland) bleibt offen. Dort insbesondere den Goldschein auf dem Zielbildschirm, die Pegelreaktion beim Sprechen sowie Fokus und Menüposition bei 125 % prüfen.

Für die isolierte Rücknahme dieser Korrekturrunde am Ende des lokalen Branches `git revert --no-commit 1917e3c..HEAD` ausführen und die Rücknahme nach Prüfung committen. Später den Endpunkt auf den Dokumentationscommit der Korrektur begrenzen.

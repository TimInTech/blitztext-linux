# PRODUCT.md

Produktwahrheit für die Projektseite von Blitztext Linux. Kein Design, keine Tokens.

## Was es ist

Blitztext Linux ist eine Desktop-Anwendung für Linux, die gesprochene Sprache per Hotkey
aufnimmt, transkribiert und den Text in die Zwischenablage legt oder direkt an der
Cursorposition der aktiven Anwendung einfügt.

Eigenständiger Linux-Port in Python 3 / PyQt6. Entwickelt unter KDE Plasma mit Wayland,
zusätzlich nativ verifiziert unter Ubuntu 26.04 GNOME mit Wayland. Nicht die macOS-Version.

## Wer es benutzt

Zwei Gruppen, gleich wichtig:

1. **Technische Nutzer**, die eine Lösung für Diktat unter Linux suchen und sie selbst
   installieren. Sie prüfen zuerst: Läuft es auf meinem System? Was ist mit Wayland? Wie
   installiere ich es? Was kostet es?
2. **Interessierte**, die verstehen wollen, was das Werkzeug tut und warum es lokal
   arbeitet, bevor sie es installieren. Sie prüfen: Was passiert mit meinem Audio? Brauche
   ich einen API-Key? Ist es wirklich offline?

## Der eigentliche Mechanismus

Ein Hotkey ersetzt das Tippen. Aufnahme, Transkription und Ausgabe laufen in einem
Durchgang, ohne dass ein anderes Programm dazwischengeschaltet wird. Das Audio verlässt
den Rechner im Standardfall nicht.

## Belegbare Fakten

- Lizenz: MIT, Open Source.
- Version: 0.9.1 (Release v0.9.1).
- Repository: https://github.com/TimInTech/blitztext-linux
- Transkription lokal mit openai-whisper oder faster-whisper (Standard).
- Optionale Cloud-Transkription über OpenAI oder OpenRouter überträgt Audio an den Anbieter.
- Optional KI-Workflows über OpenRouter oder OpenAI, nur mit eigenem API-Key.
- Automatisches Einfügen setzt einen laufenden `ydotoold` voraus.
- Installation über `git clone` und `bash scripts/install.sh`; Flatpak ist noch nicht
  verfügbar.

## Was diese Seite leisten muss

Beide Gruppen in den ersten Sekunden bedienen: dass es funktioniert und wie es sich
anfühlt (technisch Belegbares), und dass es lokal und kostenlos bleibt (Vertrauen).

## Harte Vorgaben

- **Screenshots sind verbindlich.** Alle vorhandenen Aufnahmen aus `public/screenshots/`
  und `public/images/` bleiben erhalten und werden gezeigt. Keine erfundenen Produkt-UI.
- **Installationsanleitung ist verbindlich.** Befehle, Reihenfolge, Voraussetzungen und
  Hinweise aus dem Abschnitt Installation bleiben inhaltlich unverändert.
- Keine erfundenen Zahlen, Bewertungen, Kundenstimmen oder Vergleiche.
- Deutsch als Hauptsprache, Englisch als zweite Sprache parallel gepflegt.
- Keine Adresse, kein Impressum, keine Datenschutzseite (bewusste Entscheidung, siehe
  `docs/rechtliches/`).

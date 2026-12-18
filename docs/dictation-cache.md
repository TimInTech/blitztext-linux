# Diktat-Cache und Verlauf

Blitztext speichert Aufnahmen als WAV mit JSON-Metadaten einschließlich Rohtext und Ergebnis unter `/run/user/<uid>/dictation-cache/`. Fehlt ein sicherer Laufzeitordner, verwendet es einen privaten Ordner im temporären Verzeichnis. Der Cache hält bis zu 20 Aufnahmen, höchstens 24 Stunden und insgesamt bis zu 256 MiB WAV-Daten. Die Bereinigung erfolgt bei Zugriff. Mit `"dictation_cache_enabled": false` in `~/.config/blitztext-linux/config.json` lassen sich Speicherung und Zugriff abschalten. Bereits gespeicherte Dateien werden dadurch nicht sofort gelöscht.

„Neu transkribieren“ verwendet das aktuelle Modell und die aktuelle Sprache. Im lokalen Modus aufgenommene Diktate bleiben bei der Spracherkennung lokal. „Neu aufbereiten“ sendet nur den Rohtext an den gewählten LLM-Anbieter. Die Text-Aktion gilt für „Diktieren & verbessern“. Eigene Endpunkte werden in den Einstellungen konfiguriert. Bei fehlgeschlagener Aufbereitung steht der Rohtext im Verlauf zur Verfügung. Beide Aktionen erzeugen einen neuen Eintrag und kopieren ihn ohne automatisches Einfügen.

Bei normalen Aufnahmen prüft Blitztext das aktive Fenster unter X11 mit `xdotool` und unter KDE-Wayland mit `kdotool`. Bei erkanntem Fensterwechsel bleibt der Text in der Zwischenablage. Ohne Hilfsprogramm oder auf anderen Wayland-Desktops ist der Wechsel nicht erkennbar. Automatisches Einfügen kann dann trotzdem stattfinden.

Die Medienpause verwendet `playerctl` und funktioniert mit MPRIS-kompatiblen Playern. Nur zuvor laufende und erfolgreich pausierte Player werden fortgesetzt. Ohne `playerctl` entfällt die Pause. Mit `"pause_media": false` lässt sie sich abschalten.

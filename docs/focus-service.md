# Fenstererkennung beim Diktieren

Unter X11 fragt der Dienst das aktive Fenster mit `xdotool` ab, unter
KDE-Wayland mit `kdotool`. Unter anderem Wayland oder ohne passendes
Hilfsprogramm bleibt das Ziel unbekannt. Das gilt auch bei Fehlern und nach
zwei Sekunden Wartezeit. In diesen Fällen sollte die aufrufende Anwendung
nur die Zwischenablage befüllen. Automatisches Einfügen setzt zwei bekannte,
übereinstimmende Fensterkennungen voraus.

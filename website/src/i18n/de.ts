import { product } from '../data/product';

/**
 * Deutsche Texte (Standardsprache unter /).
 * Alle Produktaussagen sind im App-Repository TimInTech/blitztext-linux
 * (README.md, docs/setup.md und App-Code) verifiziert.
 */
export const de = {
  lang: 'de',
  htmlLang: 'de',
  otherLangUrl: '/en/',
  meta: {
    title: 'Blitztext Linux – Diktieren und Vorlesen auf dem Linux-Desktop',
    description:
      'Mit Blitztext Linux diktierst du per Tastendruck und lässt dir Texte vorlesen. Die inoffizielle Linux-Portierung läuft lokal mit Whisper und Piper, auf Wunsch mit KI.',
    ogImage: '/images/og-de.png',
    ogImageAlt: 'Blitztext Linux: Dein lokaler KI-Sprachassistent für KDE Plasma und Wayland',
  },
  skipLink: 'Zum Inhalt springen',
  nav: {
    features: 'Funktionen',
    flow: 'Ablauf',
    screenshots: 'Screenshots',
    install: 'Installation',
    faq: 'FAQ',
    github: 'GitHub',
    githubLabel: 'Blitztext Linux auf GitHub (öffnet das App-Repository)',
    langSwitch: 'English',
    menuLabel: 'Menü',
    menuOpen: 'Menü öffnen',
    menuClose: 'Menü schließen',
    homeLabel: 'Blitztext Linux: Startseite',
  },
  hero: {
    port: 'Inoffizielle Linux-Portierung',
    title: 'Diktieren & vorlesen',
    platform: 'unter Linux.',
    lead: 'Halte Alt gedrückt und sprich. Blitztext Linux schreibt mit und liest dir Texte vor. Beides funktioniert lokal auf deinem Desktop. Auf Wunsch überarbeitet KI dein Diktat.',
    ctaPrimary: 'Installieren',
    demo: 'Demo ansehen',
    demoAlt: 'Ein Diktat wird eingefügt und danach im Prompt-Fenster für einen Coding-Agenten aufbereitet.',
    close: 'Demo schließen',
    facts: 'Open Source · MIT-Lizenz · KDE Plasma & GNOME',
  },
  flow: {
    title: 'Diktieren und vorlesen',
    steps: [
      {
        title: 'Vom Mikrofon zum Cursor',
        text: 'Halte Alt gedrückt oder klicke auf das Mikrofon. Whisper transkribiert deine Aufnahme standardmäßig lokal und Blitztext kopiert den Text in die Zwischenablage. Mit laufendem ydotoold kann Blitztext den Text direkt am Cursor einfügen.',
      },
      {
        title: 'Texte anhören und speichern',
        text: 'Öffne „Vorlesen“ und füge deinen Text ein. Für die lokale Wiedergabe installierst du Piper und eine Stimme, alternativ kannst du OpenAI Cloud TTS wählen. Du kannst die Sprachausgabe als MP3, Ogg Opus oder WAV exportieren.',
      },
    ],
  },
  features: {
    title: 'Neue Funktionen',
    lead: `In Entwicklung seit Version ${product.version}`,
    ctrl: 'Strg',
    shift: 'Umschalt',
    window: 'Im Hauptfenster',
    anyWindow: 'In jedem Blitztext-Fenster',
    items: {
      prompt: {
        title: 'Prompt aus Diktat',
        text: 'Diktiere eine Aufgabe oder füge Text ein und wähle ein Ziel wie Claude Code oder Codex. Dein KI-Anbieter erhält den Aufgabentext und erstellt einen Prompt. Du bearbeitest und kopierst ihn selbst, ohne dass Blitztext ihn an einen Agenten sendet.',
        alt: 'Prompt-Fenster mit diktierter Aufgabe, Analyse und bearbeitbarem Ergebnis',
      },
      agent: {
        title: 'Coding-Agenten starten',
        text: 'Wähle einen gespeicherten Arbeitsbereich und ein Profil aus. Blitztext zeigt dir den Startbefehl zum Prüfen und Kopieren. Du führst ihn selbst in deinem Terminal aus.',
        alt: 'Agentenstart mit Arbeitsbereich, Profil und Vorschau des Terminalbefehls',
      },
      collections: {
        title: 'Diktat-Sammlungen',
        text: 'Sammle Ideen zu einem Projekt in einer eigenen Markdown-Datei, lokal oder in einem bestehenden Obsidian-Vault. Jeder Eintrag erhält einen Zeitstempel. Im Editor kannst du die Sammlung überarbeiten und an den Prompt-Generator weitergeben.',
        alt: 'Sammlungseditor mit den Einträgen der Sammlung Projektideen',
      },
      commands: {
        title: 'Befehle-Menü',
        text: 'Öffne „Befehle“ im Tray, um einen Terminalbefehl aus deiner Markdown-Datei zu kopieren. Du entscheidest selbst, wo du ihn einfügst und ausführst. Einträge, die wie Zugangsdaten aussehen, bleiben ausgeblendet.',
        alt: 'Untermenü „Befehle“ mit Docker- und Git-Gruppen und zwei Docker-Befehlen',
      },
      settings: {
        title: 'Einstellungen mitnehmen',
        text: 'Exportiere unter „Allgemein“ deine Einstellungen als JSON-Datei. API-Schlüssel, Verlauf, Audio und Sammlungen bleiben auf dem alten Rechner. Beim Import siehst du jede Änderung im Vergleich und bestätigst Cloud-Verbindungen separat.',
        alt: 'Allgemeine Einstellungen mit den Schaltflächen für Export und Import',
      },
      whatsapp: {
        title: 'WhatsApp-Sprachnachrichten',
        text: 'Ziehe gespeicherte Sprachnachrichten ins Hauptfenster. Blitztext sortiert WhatsApp-Dateien nach Datum und Uhrzeit im Dateinamen. Du kannst die Reihenfolge ändern, bevor Blitztext die Aufnahmen lokal in Text umwandelt.',
        alt: 'Das Blitztext-Hauptfenster im lokalen Modus als Ablageziel für Audiodateien',
      },
    },
    workflowsTitle: 'Die fünf Workflows',
    workflowsNote:
      'Workflows mit KI-Kennzeichnung benötigen einen API-Key für OpenAI, OpenRouter oder einen eigenen OpenAI-kompatiblen Endpoint. Ohne Key bleiben sie deaktiviert, Diktat und lokale Transkription funktionieren weiterhin.',
    colWorkflow: 'Workflow',
    colHotkey: 'Hotkey',
    colLlm: 'KI',
    colDesc: 'Beschreibung',
    llmYes: 'Ja',
    llmNo: 'Nein',
    workflows: [
      { name: 'Diktieren', hotkey: 'Alt (halten)', llm: false, desc: 'Standard: aufnehmen, transkribieren, Text ausgeben.' },
      { name: 'Diktieren · lokal', hotkey: 'Meta + Shift + H', llm: false, desc: 'Erzwingt eine rein lokale Offline-Transkription.' },
      { name: 'Diktieren & verbessern', hotkey: 'Meta + Shift + T', llm: true, desc: 'Transkribiert und schreibt das Ergebnis mit der gewählten Text-Aktion um.' },
      { name: 'Sachlich formulieren', hotkey: 'Meta + Shift + D', llm: true, desc: 'Dampf ablassen: macht aus Frust eine sachliche Nachricht.' },
      { name: 'Emojis ergänzen', hotkey: 'Meta + Shift + E', llm: true, desc: 'Reichert die Nachricht mit passenden Emojis an.' },
    ],
  },
  screenshots: {
    title: 'Screenshots',
    lead: 'Vom ersten Diktat bis zum Audio-Export.',
    groupWidget: 'Das Widget',
    groupCompose: 'Texte bearbeiten',
    groupSettings: 'Einstellungen',
    groupMore: 'Weitere Ansichten',
    items: [
      {
        src: '/screenshots/main-idle-de.png',
        alt: 'Single-Panel-Widget mit goldenem Mikrofon-Button, Umschalter „Lokal | Mit KI“, Zustandszeile und Werkzeugleiste',
        caption: 'Widget: bereit',
      },
      {
        src: '/screenshots/main-recording-de.png',
        alt: 'Single-Panel-Widget während einer laufenden Aufnahme mit gelbem Statuspunkt, Timer und animierten Wellenbalken',
        caption: 'Widget: Aufnahme läuft',
      },
      {
        src: '/screenshots/main-processing-de.png',
        alt: 'Single-Panel-Widget während der Transkription mit rotierendem goldenem Fortschrittsring um das Mikrofon',
        caption: 'Widget: Transkription',
      },
      {
        src: '/screenshots/main-menu-de.png',
        alt: 'Detail-Popup des Widgets für „Mit KI“ mit Aktion, Schreibstil, KI-Anbieter, Whisper-Modell, Fertig, Sammel-Diktat und Verwerfen',
        caption: 'Widget: Lokal | Mit KI und Details',
      },
      {
        src: '/screenshots/compose-de.png',
        alt: 'Compose-Fenster mit Entwurfsbereich links, KI-Ergebnis rechts, Text-Aktion sowie Schaltflächen zum Verbessern, Kopieren und Einfügen',
        caption: 'Compose-Fenster (Entwurf)',
      },
      {
        src: '/screenshots/compose-prompt-de.png',
        alt: 'Compose-Fenster mit ausgeklappter eigener Anweisung und Schaltfläche zum Prüfen des Prompts',
        caption: 'Compose-Fenster: eigene Anweisung',
      },
      {
        src: '/screenshots/settings-speech-de.png',
        alt: 'Einstellungen, Tab Spracherkennung: Whisper-Modell, Backend, Sprache, Hotkey-Modus und Aufnahmetaste',
        caption: 'Einstellungen: Spracherkennung',
      },
      {
        src: '/screenshots/settings-ai-de.png',
        alt: 'Einstellungen, Tab Text & KI: System-Prompt, API-Key-Umgebungsvariable, LLM-Anbieter, Basis-URL, Modell, Text-Aktion und Emoji-Dichte',
        caption: 'Einstellungen: Text & KI',
      },
      {
        src: '/screenshots/settings-general-de.png',
        alt: 'Einstellungen, Tab Allgemein: Auto-Paste, Notizordner, Verlaufsgröße, Sprache der Oberfläche und Signatur',
        caption: 'Einstellungen: Allgemein',
      },
      {
        src: '/screenshots/history-de.png',
        alt: 'Verlaufsfenster mit den letzten Transkripten und Schaltflächen zum Kopieren und Löschen einzelner Einträge',
        caption: 'Transkript-Verlauf',
      },
      {
        src: '/screenshots/tts-de.png',
        alt: 'Vorlesen-Fenster mit Texteingabe, Stimmen-Auswahl und Schaltflächen zum Vorlesen und Exportieren als Audiodatei',
        caption: 'Vorlesen mit Audio-Export',
      },
      {
        src: '/screenshots/tray-menu-de.png',
        alt: 'Tray-Kontextmenü mit allen fünf Workflows, Compose-Fenster, Text-Aktionen, Diktatmodus, Verlauf und Einstellungen',
        caption: 'Tray-Menü',
      },
    ],
    trayTitle: 'Der Status auf einen Blick',
    trayLead: 'Das Tray-Icon zeigt jederzeit, was Blitztext gerade tut:',
    trayStates: [
      { src: '/screenshots/tray-idle.png', alt: 'Grünes Mikrofon-Tray-Icon', label: 'Grün: bereit' },
      { src: '/screenshots/tray-recording.png', alt: 'Rotes Mikrofon-Tray-Icon', label: 'Rot: Aufnahme läuft' },
      { src: '/screenshots/tray-processing.png', alt: 'Oranges Mikrofon-Tray-Icon', label: 'Orange: Transkription/KI arbeitet' },
      { src: '/screenshots/tray-error.png', alt: 'Graues Mikrofon-Tray-Icon', label: 'Grau: Fehler' },
    ],
  },
  localCloud: {
    title: 'Was bleibt auf deinem Rechner?',
    lead: 'Blitztext trennt klar zwischen lokaler Verarbeitung und optionalen Cloud-Funktionen.',
    localTitle: 'Läuft lokal auf deinem Rechner',
    localItems: [
      'Whisper-Transkription (openai-whisper oder faster-whisper), auch bei „Diktieren · lokal“',
      'Vorlesen mit Piper TTS (Standard-Anbieter)',
      'Diktat-Notizen und Verlauf, gespeichert ausschließlich in deinem Home-Verzeichnis',
      'Konfiguration unter ~/.config/blitztext-linux/ mit Dateirechten 0600',
    ],
    cloudTitle: 'Optional: Cloud-Funktionen',
    cloudItems: [
      'Cloud-Transkription über OpenAI oder OpenRouter überträgt die Aufnahme als Audio an den gewählten Anbieter',
      'KI-Workflows (Diktieren & verbessern, Sachlich formulieren, Emojis ergänzen) sowie Compose und Prompt-Generator nutzen einen LLM-Anbieter: OpenAI, OpenRouter oder einen eigenen OpenAI-kompatiblen Endpoint',
      'Cloud-TTS über OpenAI als Alternative zu Piper, mit einmaliger, ausdrücklicher Bestätigung vor der ersten Nutzung',
      'Für Cloud-Transkription, KI-Workflows und Cloud-TTS wird ein API-Key als Umgebungsvariable benötigt, nie in der Konfigurationsdatei gespeichert',
    ],
    note: 'Wichtig: Bei Cloud-Transkription wird Audio an den gewählten Anbieter übertragen. KI-Workflows und Cloud-TTS übertragen den jeweils zu verarbeitenden Text. Mit lokalem Whisper-Backend und ohne diese Cloud-Funktionen bleiben Aufnahme und Transkription auf deinem Rechner.',
  },
  install: {
    kicker: 'Einrichtung',
    title: 'Installation',
    lead: 'Kopiere die Befehle ins Terminal. Das Installationsskript prüft dein System (Ubuntu oder Debian) und richtet die Python-Umgebung und Whisper ein. Du kannst es mehrmals ausführen.',
    steps: [
      {
        title: '1. Installieren',
        cmd: product.install.quick,
        text: 'Das Skript fragt den Betriebsmodus ab: globale Hotkeys (erfordert die input-Gruppe) oder Bedienung nur über Fenster und Tray.',
      },
      {
        title: '2. Installation prüfen',
        cmd: product.install.verify,
        text: 'Wichtig bei Hotkey-Modus: einmal neu anmelden oder neu starten, damit die input-Gruppe aktiv wird. Das Skript liefert Diagnose zu X11/Wayland und Clipboard-Backends.',
      },
      {
        title: '3. Manuell starten',
        cmd: product.install.run,
        text: 'Erscheint das Tray-Icon und reagieren die Hotkeys? Dann ist alles eingerichtet.',
      },
      {
        title: '4. Autostart-Dienst starten (optional)',
        cmd: product.install.autostart,
        text: 'Startet den vom Installer bereits aktivierten systemd-User-Service.',
      },
    ],
    failed: 'Bitte manuell kopieren',
    copy: 'Befehl kopieren',
    copied: 'Kopiert!',
    docsText: 'Alle Details, manuelle Installation und Fehlersuche:',
    docsLink: 'Setup-Dokumentation im App-Repository',
    flatpakTitle: 'Hinweis zu Flatpak',
    flatpakText:
      'Im App-Repository existiert ein experimenteller Flatpak-Manifest-Spike. Er ist kein Release-Kanal und nicht auf Flathub veröffentlicht. In der Sandbox fehlen zudem globale Hotkeys, Auto-Paste und die lokale Whisper-Transkription. Empfohlen bleibt das Installationsskript.',
  },
  compat: {
    title: 'Kompatibilität',
    lead: 'Blitztext Linux wird auf Kubuntu mit KDE Plasma unter Wayland entwickelt und ist dort sowie auf Ubuntu 24.04 und 26.04 mit GNOME unter Wayland getestet. Linux Mint und Lubuntu bleiben ungetestet.',
    colSystem: 'System',
    colSession: 'Session',
    colStatus: 'Status',
    colNotes: 'Hinweise',
    statusTested: 'Getestet',
    statusUntested: 'Ungetestet',
    rows: [
      { system: 'Kubuntu 26.04, KDE Plasma', session: 'Wayland', tested: true, notes: 'Referenzumgebung; ydotool ≥ 1.0 direkt über apt verfügbar.' },
      { system: 'Ubuntu 24.04, GNOME', session: 'Wayland', tested: true, notes: 'Clean-Install und Live-Test abgeschlossen; ydotool 0.1.8 benötigt für Auto-Paste zusätzlich einen ydotoold-Provider.' },
      { system: 'Ubuntu 26.04, GNOME', session: 'Wayland', tested: true, notes: 'Clean-Install und Live-Test abgeschlossen: GUI, Tray, Aufnahme, lokales Whisper, Hotkey, Zwischenablage, Auto-Paste und Autostart geprüft.' },
      { system: 'Linux Mint 22.x, Cinnamon', session: 'X11', tested: false, notes: 'Ungetestet. xclip ist voraussichtlich das Clipboard-Backend; Session und ydotoold separat prüfen.' },
      { system: 'Lubuntu 24.04 / 26.04, LXQt', session: 'X11 / Wayland', tested: false, notes: 'Ungetestet. Der Session-Typ bestimmt das Clipboard-Backend, scripts/verify.sh zeigt, was gilt.' },
    ],
    note: 'Diese Matrix beschreibt verifizierte Tests und bekannte Voraussetzungen. Sie ist keine Supportzusage für ungetestete Systeme.',
    limitsTitle: 'Einschränkungen, die du kennen solltest',
    limits: [
      'Auto-Paste benötigt ein laufendes ydotoold. Ubuntu 24.04s apt-Paket ydotool 0.1.8 enthält nur den Client; mit zusätzlichem ydotoold nutzt Blitztext symbolische Tastenkombinationen.',
      'Globale Hotkeys nutzen evdev und erfordern die Mitgliedschaft in der input-Gruppe. Systemweit können damit alle Prozesse des Benutzers Eingaben mitlesen, Blitztext daher nur in vertrauenswürdigen Umgebungen einsetzen.',
      'Ohne globale Hotkeys bleibt Blitztext voll bedienbar, über das Widget und das Tray-Menü.',
      'Fehlt ein Tray-Bereich, fällt das Icon auf das System-Theme zurück; die Farbkodierung kann dann entfallen.',
    ],
  },
  faq: {
    title: 'Häufige Fragen',
    items: [
      {
        q: 'Läuft Blitztext vollständig lokal?',
        a: 'Standardmäßig transkribiert Whisper lokal und Piper liest lokal vor. Mit einem Cloud-Transkriptionsbackend wird Audio an OpenAI oder OpenRouter gesendet. KI-Workflows und Cloud-TTS übertragen den jeweils zu verarbeitenden Text. Für vollständig lokale Nutzung wähle ein lokales Whisper-Backend und verzichte auf diese Cloud-Funktionen.',
      },
      {
        q: 'Brauche ich einen API-Key?',
        a: 'Für Cloud-Transkription, KI-Workflows, die KI in Compose, die Prompt-Erstellung und Cloud-TTS brauchst du einen API-Key. Diktat mit lokalem Whisper funktioniert ohne Key. Der Key wird als Umgebungsvariable hinterlegt (z. B. in ~/.config/blitztext-linux/secrets.env), nie in der Konfigurationsdatei.',
      },
      {
        q: 'Welche Linux-Systeme sind getestet?',
        a: 'Getestet sind Kubuntu mit KDE Plasma unter Wayland sowie Ubuntu 24.04 und 26.04 mit GNOME unter Wayland. Linux Mint (Cinnamon) und Lubuntu (LXQt) bleiben ungetestet; die Kompatibilitätsmatrix oben ist eine Diagnose-Einordnung, keine Supportzusage.',
      },
      {
        q: 'Funktioniert Auto-Paste unter Wayland?',
        a: 'Ja. Getestet auf Kubuntu mit KDE Plasma sowie Ubuntu 24.04 und 26.04 mit GNOME unter Wayland. Voraussetzung ist ein laufendes ydotoold; Ubuntu 24.04s apt-Paket ydotool 0.1.8 enthält nur den Client und braucht einen zusätzlichen Provider. Ungetestete Systeme erhalten daraus keine Supportzusage.',
      },
      {
        q: 'Kann ich Blitztext ohne globalen Hotkey verwenden?',
        a: 'Ja. Das Installationsskript bietet einen Modus ohne globale Hotkeys an. Aufnahme, Workflows, Diktat und Verlauf sind vollständig über das Widget und das Tray-Menü bedienbar.',
      },
      {
        q: 'Wo werden Konfiguration und Secrets gespeichert?',
        a: 'Die Konfiguration liegt unter ~/.config/blitztext-linux/config.json und wird mit restriktiven Rechten (0600) geschrieben. API-Keys stehen nie in dieser Datei, sie werden zur Laufzeit aus Umgebungsvariablen gelesen, empfohlen über ~/.config/blitztext-linux/secrets.env.',
      },
      {
        q: 'Ist Blitztext kostenlos und Open Source?',
        a: 'Ja. Blitztext Linux ist Open Source unter der MIT-Lizenz und kostenlos. Der gesamte Quellcode liegt öffentlich auf GitHub. Kosten können nur bei den optionalen Cloud-Anbietern entstehen, wenn du deren APIs mit eigenem Key nutzt.',
      },
      {
        q: 'Ist Flatpak bereits der empfohlene Installationsweg?',
        a: 'Nein. Es gibt einen experimentellen Flatpak-Spike im Repository, aber keinen Flatpak-Release-Kanal und keine Flathub-Veröffentlichung. In der Sandbox fehlen außerdem globale Hotkeys, Auto-Paste und lokales Whisper. Empfohlen ist das Installationsskript scripts/install.sh.',
      },
    ],
  },
  cta: {
    title: 'Bereit zum Diktieren?',
    text: 'Blitztext Linux ist kostenlos und quelloffen.',
    primary: 'Jetzt installieren',
    secondary: 'Neuestes Release ansehen',
  },
  footer: {
    productTitle: 'Produkt',
    links: {
      repo: 'App-Repository',
      releases: 'Releases',
      install: 'Installation',
      license: 'Lizenz (MIT)',
      setupDocs: 'Setup-Dokumentation',
    },
    websiteTitle: 'Diese Website',
    tagline: 'Inoffizielle Linux-Portierung von Blitztext. Der Quellcode steht unter der MIT-Lizenz.',
    original: 'Originalprojekt',
    imprint: 'Impressum (Originalprojekt)',
    privacy: 'Datenschutz (Originalprojekt)',
    langNote: 'Diese Seite gibt es auch auf Englisch.',
  },
  notFound: {
    title: 'Seite nicht gefunden',
    text: 'Die angeforderte Seite existiert nicht oder wurde verschoben.',
    back: 'Zur Startseite',
    backEn: 'To the English homepage',
  },
};

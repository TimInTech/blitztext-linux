import { product } from '../data/product';
import { de } from './de';

/**
 * English texts (served under /en/).
 * Kept structurally identical to the German dictionary — the type annotation
 * enforces that both language versions stay in sync.
 */
export const en: typeof de = {
  lang: 'en',
  htmlLang: 'en',
  otherLangUrl: '/',
  meta: {
    title: 'Blitztext Linux – Dictation and read aloud for the Linux desktop',
    description:
      'Dictate with a hotkey and listen to text on your desktop. Blitztext Linux is an unofficial Linux port with local Whisper and Piper support and optional AI tools.',
    ogImage: '/images/og-en.png',
    ogImageAlt: 'Blitztext Linux: Your local AI voice assistant for KDE Plasma and Wayland',
  },
  skipLink: 'Skip to content',
  nav: {
    features: 'Features',
    flow: 'How it works',
    screenshots: 'Screenshots',
    install: 'Install',
    faq: 'FAQ',
    github: 'GitHub',
    githubLabel: 'Blitztext Linux on GitHub (opens the app repository)',
    langSwitch: 'Deutsch',
    menuLabel: 'Menu',
    menuOpen: 'Open menu',
    menuClose: 'Close menu',
    homeLabel: 'Blitztext Linux: Home',
  },
  hero: {
    port: 'Unofficial Linux port',
    title: 'Dictate & listen',
    platform: 'on Linux.',
    lead: 'Hold Alt and speak. Blitztext Linux types what you say or reads text aloud. Both work locally on your desktop. You can also use AI to polish your dictation.',
    ctaPrimary: 'Install',
    demo: 'Watch demo',
    demoAlt: 'Blitztext pastes a dictation, then turns it into a prompt for a coding agent.',
    close: 'Close demo',
    facts: 'Open source · MIT license · KDE Plasma & GNOME',
  },
  flow: {
    title: 'Dictation and read aloud',
    steps: [
      {
        title: 'From microphone to cursor',
        text: 'Hold Alt or click the microphone. When you stop recording, Whisper transcribes your speech locally by default and Blitztext copies the text to your clipboard. With ydotoold running, Blitztext can paste it at your cursor.',
      },
      {
        title: 'Listen to text and save the audio',
        text: 'Open Read aloud and paste your text. Install Piper and a voice for local playback or choose OpenAI Cloud TTS. Export the audio as MP3, Ogg Opus or WAV.',
      },
    ],
  },
  features: {
    title: 'New features',
    lead: `In development since version ${product.version}`,
    ctrl: 'Ctrl',
    shift: 'Shift',
    window: 'In the main window',
    anyWindow: 'In any Blitztext window',
    items: {
      prompt: {
        title: 'Prompt from dictation',
        text: 'Dictate or paste a task and choose a target such as Claude Code or Codex. Your AI provider receives the task text and generates a prompt. Edit and copy it yourself before sharing it with an agent.',
        alt: 'Prompt window showing a dictated task, analysis and editable result',
      },
      agent: {
        title: 'Start a coding agent',
        text: 'Pick a saved workspace and profile. Blitztext previews the launch command for you to review and copy. You run it yourself in your terminal.',
        alt: 'Start agent dialog with workspace, profile and terminal command preview',
      },
      collections: {
        title: 'Dictation collections',
        text: 'Keep project ideas in a named Markdown file on your computer or in an existing Obsidian vault. Each entry gets a timestamp. Edit the collection and send the text to the prompt generator when you’re ready.',
        alt: 'Collections editor with entries in the Project ideas collection',
      },
      commands: {
        title: 'Commands menu',
        text: 'Open Commands in the tray to copy a terminal command from your Markdown file. Blitztext never pastes or runs it. Entries that appear to contain secrets stay hidden.',
        alt: 'Commands submenu with Docker and Git groups and two Docker commands',
      },
      settings: {
        title: 'Transfer settings',
        text: 'Export your settings as JSON from the General tab. API key values, history, audio and collections stay on the old computer. Review each change on import and confirm cloud connections separately.',
        alt: 'General settings showing the Export and Import buttons',
      },
      whatsapp: {
        title: 'WhatsApp voice messages',
        text: 'Drop saved voice messages onto the main window. Blitztext sorts WhatsApp files by the date and time in their names. You can change the order before Blitztext transcribes the recordings locally.',
        alt: 'Blitztext main window in Local mode where you can drop audio files',
      },
    },
    workflowsTitle: 'The five workflows',
    workflowsNote:
      'Workflows marked as AI require an API key for OpenAI, OpenRouter, or a custom OpenAI-compatible endpoint. Without a key they stay disabled, dictation and local transcription keep working.',
    colWorkflow: 'Workflow',
    colHotkey: 'Hotkey',
    colLlm: 'AI',
    colDesc: 'Description',
    llmYes: 'Yes',
    llmNo: 'No',
    workflows: [
      { name: 'Dictate', hotkey: 'Alt (hold)', llm: false, desc: 'Default: record, transcribe, output the text.' },
      { name: 'Dictate · local', hotkey: 'Meta + Shift + H', llm: false, desc: 'Forces a purely local offline transcription.' },
      { name: 'Dictate & improve', hotkey: 'Meta + Shift + T', llm: true, desc: 'Transcribes and rewrites the result with the selected text action.' },
      { name: 'Make it factual', hotkey: 'Meta + Shift + D', llm: true, desc: 'Steam release: turns frustration into a matter-of-fact message.' },
      { name: 'Add emojis', hotkey: 'Meta + Shift + E', llm: true, desc: 'Enriches your message with fitting emojis.' },
    ],
  },
  screenshots: {
    title: 'Screenshots',
    lead: 'From your first dictation to exporting audio.',
    groupWidget: 'The widget',
    groupCompose: 'Edit text',
    groupSettings: 'Settings',
    groupMore: 'More views',
    items: [
      {
        src: '/screenshots/main-idle-en.png',
        alt: 'Single-panel widget with a gold microphone button, a Local | With AI switch, a state line, and a tool row',
        caption: 'Widget: ready',
      },
      {
        src: '/screenshots/main-recording-en.png',
        alt: 'Single-panel widget during an active recording with an amber status dot, running timer, and animated wave bars',
        caption: 'Widget: recording',
      },
      {
        src: '/screenshots/main-processing-en.png',
        alt: 'Single-panel widget while transcribing, with a rotating gold progress ring around the microphone',
        caption: 'Widget: transcribing',
      },
      {
        src: '/screenshots/main-menu-en.png',
        alt: 'Widget details popup for With AI with action, writing style, AI provider, Whisper model, Done, batch dictation, and discard',
        caption: 'Widget: Local | With AI and details',
      },
      {
        src: '/screenshots/compose-en.png',
        alt: 'Compose window with the draft pane on the left, the AI result on the right, the text action selector, and buttons to improve, copy, and insert',
        caption: 'Compose window (draft)',
      },
      {
        src: '/screenshots/compose-prompt-en.png',
        alt: 'Compose window with the custom instruction editor expanded and a button to inspect the prompt',
        caption: 'Compose window: custom instruction',
      },
      {
        src: '/screenshots/settings-speech-en.png',
        alt: 'Settings, Speech Recognition tab: Whisper model, backend, language, hotkey mode, and recording key',
        caption: 'Settings: Speech recognition',
      },
      {
        src: '/screenshots/settings-ai-en.png',
        alt: 'Settings, Text & AI tab: system prompt, API key environment variable, LLM provider, base URL, model, text action, and emoji density',
        caption: 'Settings: Text & AI',
      },
      {
        src: '/screenshots/settings-general-en.png',
        alt: 'Settings, General tab: auto-paste, notes folder, history size, interface language, and signature',
        caption: 'Settings: General',
      },
      {
        src: '/screenshots/history-en.png',
        alt: 'History window with recent transcripts and buttons to copy or delete individual entries',
        caption: 'Transcript history',
      },
      {
        src: '/screenshots/tts-en.png',
        alt: 'Read-aloud window with text input, voice selection, and buttons to read aloud and export as an audio file',
        caption: 'Read aloud with audio export',
      },
      {
        src: '/screenshots/tray-menu-en.png',
        alt: 'Tray context menu with all five workflows, the Compose window, text actions, dictation mode, history, and settings',
        caption: 'Tray menu',
      },
    ],
    trayTitle: 'Status at a glance',
    trayLead: 'The tray icon always shows what Blitztext is doing:',
    trayStates: [
      { src: '/screenshots/tray-idle.png', alt: 'Green microphone tray icon', label: 'Green: ready' },
      { src: '/screenshots/tray-recording.png', alt: 'Red microphone tray icon', label: 'Red: recording' },
      { src: '/screenshots/tray-processing.png', alt: 'Orange microphone tray icon', label: 'Orange: transcription/AI working' },
      { src: '/screenshots/tray-error.png', alt: 'Gray microphone tray icon', label: 'Gray: error' },
    ],
  },
  localCloud: {
    title: 'What stays on your computer?',
    lead: 'Blitztext draws a clear line between local processing and optional cloud features.',
    localTitle: 'Runs locally on your machine',
    localItems: [
      'Whisper transcription (openai-whisper or faster-whisper), including the “Dictate · local” workflow',
      'Read aloud with Piper TTS (the default provider)',
      'Dictation notes and history, stored exclusively inside your home directory',
      'Configuration under ~/.config/blitztext-linux/ with 0600 file permissions',
    ],
    cloudTitle: 'Optional: cloud features',
    cloudItems: [
      'Cloud transcription through OpenAI or OpenRouter sends the audio recording to the selected provider',
      'AI workflows (Dictate & improve, Make it factual, Add emojis) as well as Compose and the prompt generator use an LLM provider: OpenAI, OpenRouter, or a custom OpenAI-compatible endpoint',
      'Cloud TTS via OpenAI as an alternative to Piper, with a one-time, explicit confirmation before first use',
      'Cloud transcription, AI workflows, and Cloud TTS require an API key provided as an environment variable, never stored in the configuration file',
    ],
    note: 'Important: cloud transcription sends audio to the selected provider. AI workflows and Cloud TTS send the text they process. With a local Whisper backend and without these cloud features, recording and transcription stay on your machine.',
  },
  install: {
    kicker: 'Setup',
    title: 'Installation',
    lead: 'Copy the commands into your terminal. The installer checks your Ubuntu or Debian system and sets up the Python virtual environment and Whisper. You can run it more than once.',
    steps: [
      {
        title: '1. Install',
        cmd: product.install.quick,
        text: 'The script asks for the operating mode: global hotkeys (requires the input group) or window/tray-only operation.',
      },
      {
        title: '2. Verify the installation',
        cmd: product.install.verify,
        text: 'Important for hotkey mode: log out and back in (or reboot) once so the input group becomes active. The script provides diagnostics for X11/Wayland and clipboard backends.',
      },
      {
        title: '3. Start manually',
        cmd: product.install.run,
        text: 'Does the tray icon appear and do the hotkeys respond? Then everything is set up.',
      },
      {
        title: '4. Start the autostart service (optional)',
        cmd: product.install.autostart,
        text: 'Starts the systemd user service already enabled by the installer.',
      },
    ],
    failed: 'Please copy manually',
    copy: 'Copy command',
    copied: 'Copied!',
    docsText: 'All details, manual installation, and troubleshooting:',
    docsLink: 'Setup documentation in the app repository',
    flatpakTitle: 'A note on Flatpak',
    flatpakText:
      'The app repository contains an experimental Flatpak manifest spike. It is not a release channel and not published on Flathub. Inside the sandbox, global hotkeys, auto-paste, and local Whisper transcription are unavailable. The install script remains the recommended path.',
  },
  compat: {
    title: 'Compatibility',
    lead: 'Blitztext Linux is developed on Kubuntu with KDE Plasma on Wayland and tested there as well as on Ubuntu 24.04 and 26.04 with GNOME on Wayland. Linux Mint and Lubuntu remain untested.',
    colSystem: 'System',
    colSession: 'Session',
    colStatus: 'Status',
    colNotes: 'Notes',
    statusTested: 'Tested',
    statusUntested: 'Untested',
    rows: [
      { system: 'Kubuntu 26.04, KDE Plasma', session: 'Wayland', tested: true, notes: 'Reference environment; ydotool ≥ 1.0 available directly via apt.' },
      { system: 'Ubuntu 24.04, GNOME', session: 'Wayland', tested: true, notes: 'Clean install and live test completed; ydotool 0.1.8 needs an additional ydotoold provider for auto-paste.' },
      { system: 'Ubuntu 26.04, GNOME', session: 'Wayland', tested: true, notes: 'Clean install and live test completed: GUI, tray, recording, local Whisper, hotkey, clipboard, auto-paste, and autostart verified.' },
      { system: 'Linux Mint 22.x, Cinnamon', session: 'X11', tested: false, notes: 'Untested. xclip is expected to be the clipboard backend; verify the session and ydotoold separately.' },
      { system: 'Lubuntu 24.04 / 26.04, LXQt', session: 'X11 / Wayland', tested: false, notes: 'Untested. The session type decides the clipboard backend, scripts/verify.sh shows which one applies.' },
    ],
    note: 'This matrix describes verified tests and known prerequisites. It is not a support promise for untested systems.',
    limitsTitle: 'Limitations you should know about',
    limits: [
      'Auto-paste requires a running ydotoold service. Ubuntu 24.04’s apt package for ydotool 0.1.8 contains only the client; with an additional ydotoold provider, Blitztext uses symbolic shortcuts.',
      'Global hotkeys use evdev and require membership in the input group. At the system level, this means all of the user’s processes could read input, only use Blitztext in environments you trust.',
      'Without global hotkeys, Blitztext remains fully usable, via the widget and the tray menu.',
      'If no tray area is available, the icon falls back to the system theme; the color coding may then not apply.',
    ],
  },
  faq: {
    title: 'Frequently asked questions',
    items: [
      {
        q: 'Does Blitztext run fully locally?',
        a: 'By default, Whisper transcribes locally and Piper reads aloud locally. A cloud transcription backend sends audio to OpenAI or OpenRouter. AI workflows and Cloud TTS send the text they process. For fully local use, select a local Whisper backend and avoid these cloud features.',
      },
      {
        q: 'Do I need an API key?',
        a: 'Cloud transcription, AI workflows, AI in Compose, prompt generation, and Cloud TTS require an API key. Dictation with local Whisper works without a key. The key is provided as an environment variable (e.g. in ~/.config/blitztext-linux/secrets.env), never stored in the configuration file.',
      },
      {
        q: 'Which Linux systems are tested?',
        a: 'Tested systems are Kubuntu with KDE Plasma on Wayland and Ubuntu 24.04 and 26.04 with GNOME on Wayland. Linux Mint (Cinnamon) and Lubuntu (LXQt) remain untested; the compatibility matrix above is diagnostic guidance, not a support promise.',
      },
      {
        q: 'Does auto-paste work on Wayland?',
        a: 'Yes. Tested on Kubuntu with KDE Plasma and on Ubuntu 24.04 and 26.04 with GNOME on Wayland. A running ydotoold service is required; Ubuntu 24.04’s apt package for ydotool 0.1.8 contains only the client and needs an additional provider. This is not a support promise for untested systems.',
      },
      {
        q: 'Can I use Blitztext without a global hotkey?',
        a: 'Yes. The install script offers a mode without global hotkeys. Recording, workflows, dictation, and history are fully usable via the widget and the tray menu.',
      },
      {
        q: 'Where are configuration and secrets stored?',
        a: 'The configuration lives at ~/.config/blitztext-linux/config.json and is written with restrictive permissions (0600). API keys are never stored in that file, they are read from environment variables at runtime, preferably via ~/.config/blitztext-linux/secrets.env.',
      },
      {
        q: 'Is Blitztext free and open source?',
        a: 'Yes. Blitztext Linux is open source under the MIT license and free of charge. The entire source code is public on GitHub. Costs can only arise with the optional cloud providers if you use their APIs with your own key.',
      },
      {
        q: 'Is Flatpak already the recommended installation path?',
        a: 'No. There is an experimental Flatpak spike in the repository, but no Flatpak release channel and no Flathub publication. Inside the sandbox, global hotkeys, auto-paste, and local Whisper are unavailable. The recommended path is the install script scripts/install.sh.',
      },
    ],
  },
  cta: {
    title: 'Ready to dictate?',
    text: 'Blitztext Linux is free and open source.',
    primary: 'Install now',
    secondary: 'View the latest release',
  },
  footer: {
    productTitle: 'Product',
    links: {
      repo: 'App repository',
      releases: 'Releases',
      install: 'Installation',
      license: 'License (MIT)',
      setupDocs: 'Setup documentation',
    },
    websiteTitle: 'This website',
    tagline: 'Unofficial Linux port of Blitztext. The source code is available under the MIT license.',
    original: 'Original project',
    imprint: 'Imprint (original project)',
    privacy: 'Privacy policy (original project)',
    langNote: 'This page is also available in German.',
  },
  notFound: {
    title: 'Page not found',
    text: 'The requested page does not exist or has been moved.',
    back: 'Zur deutschen Startseite',
    backEn: 'To the English homepage',
  },
};

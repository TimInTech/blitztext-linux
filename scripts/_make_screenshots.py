"""Generate README screenshots and banner assets for Blitztext Linux.

The script renders the current PyQt6 widgets offscreen and builds language-specific
banner images from real UI screenshots.

Usage:
    PYTHONPATH=. QT_QPA_PLATFORM=offscreen .venv/bin/python scripts/_make_screenshots.py [out_dir]

Windows are rendered at devicePixelRatio 2 (``BLITZTEXT_SHOT_DPR=1`` for 1x; the
offscreen screen is configured by the script). The
script runs in a throw-away HOME/XDG tree and removes credential-like variables
from the environment, so no real configuration, history or key is read.

Default output directory:
    docs/screenshots/linux
"""
from __future__ import annotations

import json
import os
import sys
import tempfile
import time
from datetime import datetime
from pathlib import Path
from types import SimpleNamespace

from PIL import Image, ImageDraw, ImageFilter, ImageFont
from PyQt6.QtCore import Qt
from PyQt6.QtGui import QTextCursor
from PyQt6.QtWidgets import QApplication

from app import theme
from app.blitztext_linux import BlitztextApp, Config, SettingsDialog
from app.agent_ui import AgentDialog
from app.collections_window import CollectionsWindow
from app.compose_window import ComposeWindow
from app.config import BlitztextConfig
from app.history_panel import HistoryPanel
from app.i18n import set_language, t, tq
from app.llm_service import LLMService, WorkflowType
from app.main_window import MainWindow
from app.note_collections import CollectionStore
from app.paste_service import PasteService
from app.prompt_window import PromptWindow
from app.snippet_menu import SnippetMenu
from app.tts_window import TtsWindow

SCREENSHOT_DIR = Path("docs/screenshots/linux")
CANVAS_SIZE = (1280, 640)
BACKGROUND_TOP = "#07111f"
BACKGROUND_BOTTOM = "#02060d"
ACCENT = "#2db2ff"
CARD_BG = (14, 24, 38, 214)
CARD_BORDER = (50, 127, 194, 140)
TEXT_PRIMARY = "#eef6ff"
TEXT_SECONDARY = "#8ea6c1"
LABEL_BG = (37, 174, 255, 220)

LANG_COPY = {
    "en": {
        "banner": "Banner-en.png",
        "hero": "Your local AI voice assistant for Linux",
        "sub": "Record speech, transcribe locally or online, optionally rewrite it with AI, and paste it directly into the active app.",
        "flow": "Record  •  Transcribe  •  Rewrite  •  Paste",
        "feature_title": "Current highlights",
        "tag_new": "NEW",
        "chips": [
            ("Prompt generator", "Turn a dictated task into an editable prompt for your coding agent."),
            ("Agent start", "Build a copy-only terminal command from a workspace and a profile."),
            ("Dictation collections", "Collect dictations in named Markdown files, locally or in your vault."),
            ("Settings transfer", "Export and import settings without API keys, with a change preview."),
        ],
        "labels": {
            "main": "Main window",
            "compose": "Compose window",
            "workflows": "Settings → AI Workflows",
            "tray": "Tray presets",
        },
        "compose_input": "Please help me write a concise follow-up email for our product meeting earlier today.",
        "compose_output": "Hi team,\n\nThank you for the productive discussion today. Here are the key action items we agreed on:\n\n• Finalise the API contract by Friday\n• Schedule a follow-up review for next Tuesday\n• Share the updated roadmap with stakeholders\n\nLet me know if I missed anything.\n\nBest,",
        "custom_prompt": "Write a friendly and concise message. Keep all key action items direct.",
        "history_entries": [
            ("Please move tomorrow's team sync to 10:00.", False),
            ("Could you send me the updated rollout plan afterwards?", True),
            ("The draft is ready and stored in the shared project folder.", False),
        ],
        "tts_text": "Read this short summary aloud with the current voice settings.",
        "tts_voice": "en_US-amy-medium",
        "prompt_dictation": "Please look into why the login fails when the password contains special characters. Reproduce it first, then fix it in the backend and add a test for it.",
        "prompt_analysis": "(1) Goal: logins with special characters in the password succeed.\n(2) Missing context: which auth module and test runner the project uses.\n(3) Risk: changing the hashing path could lock out existing users.\n(4) Check: a regression test with a password containing quotes and umlauts.",
        "prompt_result": "Investigate and fix the login failure for passwords that contain special characters.\n\n1. Reproduce the bug with a failing test (password with quotes, backslashes and umlauts).\n2. Find the cause in the backend authentication code. Do not change how existing passwords are hashed.\n3. Fix it with the smallest possible change.\n4. Run the full test suite once at the end and report the result.\n\nDone when: the new test passes, existing tests still pass, and no user data format changed.",
        "prompt_model": "gpt-4.1-mini",
        "agent_prompt": "Review the open pull request for the checkout flow and list risky changes.",
        "agent_workspaces": [{"main_dir": "/home/user/projects/webshop", "extra_dirs": ["/home/user/projects/shared-docs"]}],
        "agent_profiles": [
            {"name": "Code review (read-only)", "cli": "codex", "plan_mode": True},
            {"name": "Feature work", "cli": "claude"},
            {"name": "Chat", "cli": "hermes"},
        ],
        "agent_profile_pick": "Feature work",
        "collection_names": ["Project ideas", "Meeting notes", "Learning"],
        "collection_active": "Project ideas",
        "collection_entries": {
            "Project ideas": [
                "Add a dark mode toggle to the settings page.",
                "Idea: let the app suggest a title for every new note.",
                "Try a weekly summary mail with the five most used notes.",
            ],
            "Meeting notes": ["Sync with Anna: rollout moves to Friday, Tom prepares the release notes."],
            "Learning": ["Look up how systemd user units handle restarts."],
        },
        "snippets": (
            "# Blitztext commands\n\n## Docker\n\n### Show running containers\n\n```bash\ndocker ps\n```\n\n"
            "### Follow logs\n\n```bash\ndocker compose logs -f\n```\n\n"
            "## Git\n\n### Short status\n\n```bash\ngit status --short --branch\n```\n\n"
            "### Last commits\n\n```bash\ngit log --oneline -n 10\n```\n"
        ),
    },
    "de": {
        "banner": "Banner-de.png",
        "hero": "Dein lokaler KI-Sprachassistent für Linux",
        "sub": "Sprache aufnehmen, lokal oder online transkribieren, optional mit KI umformulieren und direkt in die aktive Anwendung einfügen.",
        "flow": "Aufnehmen • Transkribieren • Umschreiben • Einfügen",
        "feature_title": "Aktuelle Highlights",
        "tag_new": "NEU",
        "chips": [
            ("Prompt-Generator", "Ein diktiertes Vorhaben in einen bearbeitbaren Prompt für deinen Coding-Agenten verwandeln."),
            ("Agent starten", "Aus Arbeitsbereich und Profil einen Terminalbefehl zum Kopieren erzeugen."),
            ("Diktat-Sammlungen", "Diktate in benannten Markdown-Dateien sammeln, lokal oder im Vault."),
            ("Einstellungs-Transfer", "Einstellungen ohne API-Schlüssel exportieren und mit Änderungsvorschau importieren."),
        ],
        "labels": {
            "main": "Hauptfenster",
            "compose": "Entwurfsfenster",
            "workflows": "Einstellungen → KI-Workflows",
            "tray": "Tray-Presets",
        },
        "compose_input": "Bitte hilf mir, eine knappe Nachfass-E-Mail zu unserem heutigen Produktmeeting zu schreiben.",
        "compose_output": "Hallo zusammen,\n\nvielen Dank für die produktive Diskussion heute. Hier die vereinbarten Aufgaben:\n\n• API-Vertrag bis Freitag finalisieren\n• Review-Termin für nächsten Dienstag eintragen\n• Aktualisierte Roadmap an Stakeholder verteilen\n\nBitte meldet euch, falls ich etwas vergessen habe.\n\nViele Grüße,",
        "custom_prompt": "Formuliere eine freundliche, knappe Mitteilung. Halte alle Aufgaben direkt fest.",
        "history_entries": [
            ("Bitte verschiebe das Team-Meeting morgen auf 10 Uhr.", False),
            ("Kannst du mir danach den aktualisierten Rollout-Plan schicken?", True),
            ("Der Entwurf ist fertig und liegt im gemeinsamen Projektordner.", False),
        ],
        "tts_text": "Lies diese kurze Zusammenfassung mit den aktuellen Spracheinstellungen vor.",
        "tts_voice": "de_DE-thorsten-medium",
        "prompt_dictation": "Schau bitte, warum der Login fehlschlägt, wenn das Passwort Sonderzeichen enthält. Erst reproduzieren, dann im Backend beheben und einen Test dazu schreiben.",
        "prompt_analysis": "(1) Ziel: Logins mit Sonderzeichen im Passwort funktionieren.\n(2) Fehlender Kontext: welches Auth-Modul und welcher Test-Runner genutzt wird.\n(3) Risiko: Änderungen am Hashing könnten bestehende Nutzer aussperren.\n(4) Prüfung: ein Regressionstest mit Anführungszeichen und Umlauten im Passwort.",
        "prompt_result": "Untersuche und behebe den Login-Fehler bei Passwörtern mit Sonderzeichen.\n\n1. Reproduziere den Fehler mit einem fehlschlagenden Test (Passwort mit Anführungszeichen, Backslashes und Umlauten).\n2. Finde die Ursache im Authentifizierungscode des Backends. Ändere nicht, wie bestehende Passwörter gehasht werden.\n3. Behebe den Fehler mit der kleinstmöglichen Änderung.\n4. Führe am Ende einmal die gesamte Testsuite aus und berichte das Ergebnis.\n\nFertig, wenn: der neue Test besteht, die vorhandenen Tests weiter bestehen und kein Datenformat geändert wurde.",
        "prompt_model": "gpt-4.1-mini",
        "agent_prompt": "Prüfe den offenen Pull Request zum Bezahlvorgang und liste riskante Änderungen auf.",
        "agent_workspaces": [{"main_dir": "/home/user/projekte/webshop", "extra_dirs": ["/home/user/projekte/gemeinsame-doku"]}],
        "agent_profiles": [
            {"name": "Code-Review (nur lesen)", "cli": "codex", "plan_mode": True},
            {"name": "Feature-Arbeit", "cli": "claude"},
            {"name": "Chat", "cli": "hermes"},
        ],
        "agent_profile_pick": "Feature-Arbeit",
        "collection_names": ["Projektideen", "Besprechungen", "Lernen"],
        "collection_active": "Projektideen",
        "collection_entries": {
            "Projektideen": [
                "Einen Dunkelmodus-Schalter auf der Einstellungsseite ergänzen.",
                "Idee: Die App schlägt für jede neue Notiz einen Titel vor.",
                "Eine wöchentliche Zusammenfassung per Mail mit den fünf meistgenutzten Notizen ausprobieren.",
            ],
            "Besprechungen": ["Abstimmung mit Anna: Der Rollout wandert auf Freitag, Tom bereitet die Release-Notes vor."],
            "Lernen": ["Nachschlagen, wie systemd-Benutzerdienste Neustarts behandeln."],
        },
        "snippets": (
            "# Blitztext-Befehle\n\n## Docker\n\n### Laufende Container anzeigen\n\n```bash\ndocker ps\n```\n\n"
            "### Protokoll verfolgen\n\n```bash\ndocker compose logs -f\n```\n\n"
            "## Git\n\n### Kurzer Status\n\n```bash\ngit status --short --branch\n```\n\n"
            "### Letzte Commits\n\n```bash\ngit log --oneline -n 10\n```\n"
        ),
    },
}


def _font(size: int, bold: bool = False) -> ImageFont.FreeTypeFont | ImageFont.ImageFont:
    candidates = [
        "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf" if bold else "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
        "/usr/share/fonts/truetype/liberation2/LiberationSans-Bold.ttf" if bold else "/usr/share/fonts/truetype/liberation2/LiberationSans-Regular.ttf",
    ]
    for path in candidates:
        if Path(path).is_file():
            return ImageFont.truetype(path, size=size)
    return ImageFont.load_default()


FONT_TITLE = _font(52, bold=True)
FONT_SUBTITLE = _font(21, bold=False)
FONT_FLOW = _font(17, bold=True)
FONT_FEATURE_TITLE = _font(20, bold=True)
FONT_CARD_TITLE = _font(19, bold=True)
FONT_CARD_TEXT = _font(14, bold=False)
FONT_LABEL = _font(14, bold=True)


app: QApplication | None = None


def _process_events(cycles: int = 10) -> None:
    assert app is not None
    for _ in range(cycles):
        app.processEvents()


def _grab(widget, path: Path) -> None:
    widget.show()
    _process_events()
    widget.grab().save(str(path))
    widget.hide()
    print(f"  ✓ {path.name}")


def _rounded_panel(base: Image.Image, box: tuple[int, int, int, int], radius: int = 24) -> None:
    overlay = Image.new("RGBA", base.size, (0, 0, 0, 0))
    draw = ImageDraw.Draw(overlay)
    draw.rounded_rectangle(box, radius=radius, fill=CARD_BG, outline=CARD_BORDER, width=2)
    glow = overlay.filter(ImageFilter.GaussianBlur(18))
    base.alpha_composite(glow)
    base.alpha_composite(overlay)


def _resize_card(image_path: Path, size: tuple[int, int]) -> Image.Image:
    if not image_path.exists():
        raise FileNotFoundError(f"Required screenshot missing for banner composite: {image_path}")
    try:
        image = Image.open(image_path).convert("RGBA")
    except OSError as exc:
        raise OSError(f"Failed to load screenshot {image_path}: {exc}") from exc
    image.thumbnail(size, Image.Resampling.LANCZOS)
    panel = Image.new("RGBA", size, (0, 0, 0, 0))
    x = (size[0] - image.width) // 2
    y = (size[1] - image.height) // 2
    panel.alpha_composite(image, (x, y))
    return panel


def _draw_multiline(draw: ImageDraw.ImageDraw, text: str, xy: tuple[int, int], width: int, font, fill: str, line_gap: int = 6) -> int:
    x, y = xy
    words = text.split()
    lines: list[str] = []
    current = ""
    for word in words:
        trial = f"{current} {word}".strip()
        if draw.textlength(trial, font=font) <= width or not current:
            current = trial
        else:
            lines.append(current)
            current = word
    if current:
        lines.append(current)
    for line in lines:
        draw.text((x, y), line, font=font, fill=fill)
        y += font.size + line_gap
    return y


def _capture_tray_menu(config: BlitztextConfig, lang: str, path: Path, commands_path: Path | None = None) -> None:
    assert app is not None
    original_start = BlitztextApp.start_hotkey_worker
    original_load = Config.load

    def fake_start(self) -> None:  # pragma: no cover - helper only
        self.hotkey_worker = None
        self.hotkey_thread = None

    def fake_load(cls, path: Path | None = None):  # pragma: no cover - helper only
        return config

    BlitztextApp.start_hotkey_worker = fake_start
    Config.load = classmethod(fake_load)
    try:
        tray = BlitztextApp(app)
        tray.stop_hotkey_worker()
        tray.config.writing_preset = "kurz_praezise"
        tray._refresh_preset_menu()
        tray.menu.ensurePolished()
        tray.menu_preset.ensurePolished()
        tray.menu.setAttribute(Qt.WidgetAttribute.WA_DontShowOnScreen, True)
        tray.menu_preset.setAttribute(Qt.WidgetAttribute.WA_DontShowOnScreen, True)
        tray.menu.show()
        tray.menu_preset.show()
        _process_events(12)

        menu_img = tray.menu.grab().toImage()
        submenu_img = tray.menu_preset.grab().toImage()
        with tempfile.NamedTemporaryFile(suffix=".png", delete=False) as menu_file:
            menu_tmp = Path(menu_file.name)
        with tempfile.NamedTemporaryFile(suffix=".png", delete=False) as submenu_file:
            submenu_tmp = Path(submenu_file.name)
        try:
            menu_img.save(str(menu_tmp))
            submenu_img.save(str(submenu_tmp))
            menu = Image.open(menu_tmp).convert("RGBA")
            submenu = Image.open(submenu_tmp).convert("RGBA")
        finally:
            menu_tmp.unlink(missing_ok=True)
            submenu_tmp.unlink(missing_ok=True)

        canvas = Image.new("RGBA", (menu.width + submenu.width + 32, max(menu.height, submenu.height) + 12), (0, 0, 0, 0))
        canvas.alpha_composite(menu, (0, 6))
        canvas.alpha_composite(submenu, (menu.width + 32, 24))
        canvas.save(path)
        print(f"  ✓ {path.name}")

        if commands_path is not None:
            _capture_commands_chain(tray, commands_path)

        tray.menu.close()
        tray.menu_preset.close()
        tray.tray_icon.hide()
    finally:
        BlitztextApp.start_hotkey_worker = original_start
        Config.load = original_load


def _make_banner(lang: str, out_dir: Path) -> None:
    copy = LANG_COPY[lang]
    canvas = Image.new("RGBA", CANVAS_SIZE, BACKGROUND_BOTTOM)
    bg = Image.new("RGBA", CANVAS_SIZE, (0, 0, 0, 0))
    bg_draw = ImageDraw.Draw(bg)
    for i in range(CANVAS_SIZE[1]):
        ratio = i / max(1, CANVAS_SIZE[1] - 1)
        top = tuple(int(int(BACKGROUND_TOP[j:j + 2], 16) * (1 - ratio) + int(BACKGROUND_BOTTOM[j:j + 2], 16) * ratio) for j in (1, 3, 5))
        bg_draw.line((0, i, CANVAS_SIZE[0], i), fill=top + (255,))
    canvas.alpha_composite(bg)

    draw = ImageDraw.Draw(canvas)
    draw.ellipse((54, 52, 126, 124), fill=(13, 150, 255, 255), outline=(70, 194, 255, 255), width=3)
    draw.ellipse((79, 74, 101, 96), fill=(8, 16, 30, 255))
    draw.rectangle((88, 94, 92, 116), fill=(8, 16, 30, 255))
    draw.arc((68, 100, 112, 132), 20, 160, fill=(70, 194, 255, 255), width=4)

    y = 44
    draw.text((150, y), "Blitztext Linux", font=FONT_TITLE, fill=TEXT_PRIMARY)
    y += FONT_TITLE.size + 10
    y = _draw_multiline(draw, copy["hero"], (150, y), 540, FONT_SUBTITLE, TEXT_SECONDARY, line_gap=4)
    y += 8
    y = _draw_multiline(draw, copy["sub"], (150, y), 540, FONT_CARD_TEXT, "#c7d8ea", line_gap=4)
    y += 12
    draw.text((150, y), copy["flow"], font=FONT_FLOW, fill=ACCENT)
    y += FONT_FLOW.size + 12
    draw.text((150, y), copy["feature_title"], font=FONT_FEATURE_TITLE, fill=TEXT_PRIMARY)

    card_positions = [
        (60, 268),
        (370, 268),
        (60, 448),
        (370, 448),
    ]
    card_w = 290
    card_h = 162
    for index, ((title, desc), (x0, y0)) in enumerate(zip(copy["chips"], card_positions, strict=False)):
        x1 = x0 + card_w
        y1 = y0 + card_h
        _rounded_panel(canvas, (x0, y0, x1, y1), radius=18)
        draw.rounded_rectangle((x0 + 16, y0 + 16, x0 + 70, y0 + 44), radius=10, fill=LABEL_BG)
        draw.text((x0 + 27, y0 + 21), copy["tag_new"], font=FONT_LABEL, fill="#03111f")
        draw.text((x0 + 16, y0 + 58), title, font=FONT_CARD_TITLE, fill=TEXT_PRIMARY)
        _draw_multiline(draw, desc, (x0 + 16, y0 + 84), card_w - 30, FONT_CARD_TEXT, TEXT_SECONDARY, line_gap=4)

    screenshots = {
        "main": out_dir / f"main-idle-{lang}.png",
        "compose": out_dir / f"compose-{lang}.png",
        "workflows": out_dir / f"settings-ai-{lang}.png",
        "tray": out_dir / f"tray-menu-{lang}.png",
    }

    placements = [
        (screenshots["main"], (730, 52), (230, 230), copy["labels"]["main"]),
        (screenshots["compose"], (1000, 52), (230, 230), copy["labels"]["compose"]),
        (screenshots["workflows"], (730, 342), (230, 230), copy["labels"]["workflows"]),
        (screenshots["tray"], (1000, 342), (230, 230), copy["labels"]["tray"]),
    ]

    for image_path, (x, y), size, label in placements:
        box = (x - 12, y - 12, x + size[0] + 12, y + size[1] + 42)
        _rounded_panel(canvas, box, radius=22)
        card = _resize_card(image_path, size)
        canvas.alpha_composite(card, (x, y))
        label_w = int(draw.textlength(label, font=FONT_LABEL)) + 24
        draw.rounded_rectangle((x + 12, y + size[1] + 8, x + 12 + label_w, y + size[1] + 34), radius=10, fill=(7, 22, 39, 220))
        draw.text((x + 24, y + size[1] + 13), label, font=FONT_LABEL, fill="#dcecff")

    out_path = out_dir / copy["banner"]
    canvas.convert("RGB").save(out_path, quality=95)
    print(f"  ✓ {out_path.name}")


class _FakeLLMService(LLMService):
    """Minimal LLMService stub for offscreen rendering — never calls any API."""

    def __init__(self) -> None:
        self.api_key = "SCREENSHOT_DUMMY_TOKEN"
        self.writing_preset = "standard"

    def is_configured(self) -> bool:
        return True

    def rewrite_text(self, *args, **kwargs) -> str:  # type: ignore[override]
        return ""

    def build_system_prompt(self, *args, **kwargs) -> str:  # type: ignore[override]
        return ""

    def rewrite_raw(self, *args, **kwargs) -> str:  # type: ignore[override]
        return ""


class _FakePasteService(PasteService):
    """Minimal PasteService stub — suppresses all clipboard / xdotool calls."""

    def __init__(self) -> None:
        pass

    def paste(self, text: str, force_autopaste=None) -> None:
        pass


def _tab_index(tabs, key: str) -> int:
    """Resolve a settings tab by its i18n key, independent of tab order or language."""
    target = tq(key)
    for index in range(tabs.count()):
        if tabs.tabText(index) == target:
            return index
    raise ValueError(f"Settings tab not found for key {key!r} ({target!r})")


class _StubPromptService:
    """Prompt-generator stand-in: returns canned text, never contacts a provider."""

    def __init__(self, copy: dict) -> None:
        self.model = copy["prompt_model"]
        self._answer = f"{copy['prompt_analysis']}\n<<<PROMPT>>>\n{copy['prompt_result']}"

    def is_available(self) -> bool:
        return True

    def rewrite_raw(self, *args, **kwargs) -> str:
        return self._answer


def _noop_controller(config, **extra) -> SimpleNamespace:
    """Controller stub for windows that only read config and call no-op hooks."""
    base = dict(
        config=config,
        state="IDLE",
        last_dictation="",
        toggle_prompt_recording=lambda *a, **k: None,
        show_settings_dialog=lambda *a, **k: None,
    )
    base.update(extra)
    return SimpleNamespace(**base)


def _capture_prompt_window(config: BlitztextConfig, copy: dict, path: Path) -> None:
    """Prompt window after a (stubbed) generation: dictation in, editable prompt out."""
    assert app is not None
    config.set_feature("prompt_deepen", True)
    config.set_feature("prompt_target", "generic")
    controller = _noop_controller(
        config, llm_service=_StubPromptService(copy), last_dictation=copy["prompt_dictation"]
    )
    window = PromptWindow(controller)
    window.explain.setChecked(True)
    window.open_task(copy["prompt_dictation"])
    window.input.moveCursor(QTextCursor.MoveOperation.End)  # drop the "replace" selection
    window._generate()
    for _ in range(200):  # the stub answers from a worker thread; wait for the queued signal
        _process_events(2)
        if window._pending is None:
            break
        time.sleep(0.01)
    _process_events()
    _grab(window, path)
    window.close()


def _capture_agent_dialog(config: BlitztextConfig, copy: dict, path: Path) -> None:
    """Agent start dialog with a profile selected and the copy-only command preview."""
    config.set_feature("agent_workspaces", copy["agent_workspaces"])
    config.set_feature("agent_profiles", copy["agent_profiles"])
    dialog = AgentDialog(config, prompt=copy["agent_prompt"])
    dialog.resize(620, 470)
    index = dialog.profile.findText(copy["agent_profile_pick"], Qt.MatchFlag.MatchContains)
    if index >= 0:
        dialog.profile.setCurrentIndex(index)
    _grab(dialog, path)
    dialog.close()


def _capture_collections_window(config: BlitztextConfig, copy: dict, path: Path, root: Path) -> None:
    """Collections editor with a few sample dictations in the active collection."""
    root.mkdir(parents=True, exist_ok=True)
    config.set_feature("collections_backend", "local")
    config.set_feature("collections_local_dir", str(root))
    store = CollectionStore(root)
    for number, name in enumerate(copy["collection_names"]):
        for minute, text in enumerate(copy["collection_entries"][name]):
            when = datetime(2026, 12, 14 + number, 9, 10 + 7 * minute).astimezone()
            store.append(name, text, when=when)
    config.set_feature("active_collection", copy["collection_active"])
    window = CollectionsWindow(config)
    window.reload_collections(select=copy["collection_active"])
    window.resize(760, 460)
    _grab(window, path)
    window.close()


def _grab_popup(widget) -> Image.Image:
    """Grab a menu that is shown without a visible window (WA_DontShowOnScreen)."""
    widget.ensurePolished()
    widget.setAttribute(Qt.WidgetAttribute.WA_DontShowOnScreen, True)
    widget.show()
    _process_events(12)
    with tempfile.NamedTemporaryFile(suffix=".png", delete=False) as handle:
        tmp = Path(handle.name)
    try:
        widget.grab().save(str(tmp))
        image = Image.open(tmp).convert("RGBA")
        image.load()
    finally:
        tmp.unlink(missing_ok=True)
    return image


def _capture_commands_chain(tray, path: Path) -> None:
    """Commands submenu (tray and main window) with its first group opened, side by side."""
    menu = tray.menu_snippets
    menu.refresh()
    groups = [action.menu() for action in menu.actions() if action.menu()]
    if not groups:
        raise RuntimeError("Commands menu has no groups; sample snippets missing")
    parent = _grab_popup(menu)
    group = _grab_popup(groups[0])
    scale = parent.width / menu.width()
    gap = round(20 * scale)
    canvas = Image.new("RGBA", (parent.width + gap + group.width, max(parent.height, group.height + gap) + gap), (0, 0, 0, 0))
    canvas.alpha_composite(parent, (0, gap // 2))
    # The group submenu opens next to its entry, a little lower than the parent starts.
    canvas.alpha_composite(group, (parent.width + gap, gap // 2 + round(8 * scale)))
    canvas.save(path)
    print(f"  ✓ {path.name}")
    for widget in (groups[0], menu):
        widget.close()


def _write_snippets(copy: dict) -> None:
    """Sample command snippets in the (throw-away) HOME, read by the commands menu."""
    snippets = Path.home() / ".config" / "blitztext-linux" / "snippets.md"
    snippets.parent.mkdir(parents=True, exist_ok=True)
    snippets.write_text(copy["snippets"], encoding="utf-8")



def _scroll_into_view(widget) -> None:
    """Scroll the enclosing scroll area (if any) so ``widget`` is visible."""
    from PyQt6.QtWidgets import QScrollArea

    parent = widget.parentWidget()
    while parent is not None and not isinstance(parent, QScrollArea):
        parent = parent.parentWidget()
    if parent is not None:
        parent.ensureWidgetVisible(widget, 0, 40)
        _process_events()


def _render_language_set(out_dir: Path, lang: str) -> None:
    assert app is not None
    copy = LANG_COPY[lang]
    set_language(lang)
    with tempfile.TemporaryDirectory(prefix=f"blitztext-assets-{lang}-") as tmp_dir:
        config = BlitztextConfig(config_dir=Path(tmp_dir))
        config.ui_language = lang
        config.writing_preset = "shorten"
        config.llm_provider = "openai"
        # Piper is the default provider and keeps the shot free of cloud errors.
        config.tts_provider = "piper"
        config.notes_folder = "/home/user/Blitztext-Notes"
        # The dataclass default is computed from the real home at import time; never show it.
        config.set_feature("collections_local_dir", "/home/user/Blitztext-Notizen/Sammlungen")
        config.compose_custom_preset_text = copy.get("custom_prompt", "")

        controller = SimpleNamespace(
            gui_toggle_recording=lambda *a, **k: None,
            gui_discard=lambda *a, **k: None,
            set_dictation_mode=lambda *a, **k: None,
            show_compose_window=lambda *a, **k: None,
            show_custom_prompt=lambda *a, **k: None,
            show_history_panel=lambda *a, **k: None,
            show_settings_dialog=lambda *a, **k: None,
            show_tts_window=lambda *a, **k: None,
            main_window_preset_changed=lambda *a, **k: None,
            config=config,
        )

        # 1. Main Window States
        main_win = MainWindow(controller)
        main_win.set_history_count(3)
        main_win.show()

        # 1.1 Idle
        main_win.update_state("IDLE", None, None)
        _grab(main_win, out_dir / f"main-idle-{lang}.png")

        # 1.2 Recording
        main_win.update_state("RECORDING", None, None)
        main_win._timer_label.setText("00:04")
        main_win._btn_toggle._phase = 0.35
        _grab(main_win, out_dir / f"main-recording-{lang}.png")

        # 1.3 Processing
        main_win.update_state("TRANSCRIBING", None, None)
        main_win._btn_toggle._phase = 0.25
        _grab(main_win, out_dir / f"main-processing-{lang}.png")

        # 1.4 AI action and style
        main_win.update_state("IDLE", WorkflowType.TEXT_IMPROVER, None)
        _grab(main_win, out_dir / f"main-menu-{lang}.png")
        main_win.close()

        # 2. Compose Window
        compose = ComposeWindow(_FakeLLMService(), _FakePasteService(), config)
        compose.set_input_text(copy["compose_input"])
        compose.txtOutput.setPlainText(copy["compose_output"])
        _grab(compose, out_dir / f"compose-{lang}.png")

        # 2.1 Compose with Prompt Editor expanded
        compose.edit_custom_prompt()
        compose.resize(620, 500)
        _grab(compose, out_dir / f"compose-prompt-{lang}.png")
        compose.close()

        # 3. Settings Dialog
        settings = SettingsDialog(config)
        # Per tab height so every form is fully visible without empty filler space.
        settings.tabs.setCurrentIndex(_tab_index(settings.tabs, "settings.tab.general"))
        settings.resize(560, 500)
        _grab(settings, out_dir / f"settings-general-{lang}.png")
        settings.tabs.setCurrentIndex(_tab_index(settings.tabs, "settings.tab.workflows"))
        settings.resize(560, 700)
        _grab(settings, out_dir / f"settings-ai-{lang}.png")
        settings.tabs.setCurrentIndex(_tab_index(settings.tabs, "settings.tab.speech"))
        settings.resize(560, 440)
        _grab(settings, out_dir / f"settings-speech-{lang}.png")
        # Export/import lives at the end of the General tab.
        settings.tabs.setCurrentIndex(_tab_index(settings.tabs, "settings.tab.general"))
        settings.resize(560, 500)
        settings.show()
        _process_events()
        _scroll_into_view(settings.btn_export)
        _grab(settings, out_dir / f"settings-transfer-{lang}.png")
        settings.close()

        # 3.1 Prompt generator, agent start, collections editor, commands menu
        _capture_prompt_window(config, copy, out_dir / f"prompt-{lang}.png")
        _capture_agent_dialog(config, copy, out_dir / f"agent-{lang}.png")
        _capture_collections_window(config, copy, out_dir / f"collections-{lang}.png", Path(tmp_dir) / "collections")
        _write_snippets(copy)

        # 4. History Panel
        history = HistoryPanel(max_entries=50, notes_folder="")
        history.resize(420, 460)
        for text, merged in copy["history_entries"]:
            history.add_entry(text, is_dictation=merged)
        _grab(history, out_dir / f"history-{lang}.png")
        time.sleep(0.5)
        _process_events(6)
        history.close()

        # 5. TTS Window
        tts = TtsWindow(config)
        tts.resize(720, 560)
        tts.set_text(copy["tts_text"])
        # The build host has no Piper voices installed; show a representative
        # entry instead of the empty-state label.
        tts._voice_combo.blockSignals(True)
        tts._voice_combo.clear()
        tts._voice_combo.addItem(copy["tts_voice"], userData=copy["tts_voice"])
        tts._voice_combo.setEnabled(True)
        tts._voice_combo.blockSignals(False)
        _grab(tts, out_dir / f"tts-{lang}.png")
        tts.close()

        # 6. Tray Menu
        _capture_tray_menu(config, lang, out_dir / f"tray-menu-{lang}.png", out_dir / f"tray-commands-{lang}.png")

        # 7. Banner
        _make_banner(lang, out_dir)


def _isolate_environment() -> tempfile.TemporaryDirectory:
    """Point HOME and XDG dirs to a temp tree and drop credential-like variables."""
    for name in list(os.environ):
        if any(word in name.upper() for word in ("KEY", "TOKEN", "SECRET", "PASSWORD")):
            del os.environ[name]
    tmp = tempfile.TemporaryDirectory(prefix="blitztext-shots-home-")
    home = Path(tmp.name)
    os.environ["HOME"] = str(home)
    os.environ["XDG_CONFIG_HOME"] = str(home / ".config")
    os.environ["XDG_DATA_HOME"] = str(home / ".local" / "share")
    os.environ["XDG_CACHE_HOME"] = str(home / ".cache")
    return tmp


def _configure_offscreen_screen(tmp: tempfile.TemporaryDirectory, dpr: float) -> None:
    """Give the offscreen platform a large screen with the wanted devicePixelRatio.

    A big screen keeps tall popup menus from being clipped; QT_SCALE_FACTOR renders at the
    wanted ratio while logical window sizes stay the same as at 1x.
    """
    config = Path(tmp.name) / "offscreen.json"
    config.write_text(
        json.dumps({"screens": [{"name": "shots", "x": 0, "y": 0, "width": round(1600 * dpr),
                                 "height": round(1400 * dpr), "logicalDpi": 96, "logicalBaseDpi": 96, "dpr": 1}]}),
        encoding="utf-8",
    )
    os.environ["QT_QPA_PLATFORM"] = f"offscreen:configfile={config}"
    # The offscreen plugin ignores the screen's own ratio when grabbing, so scale globally.
    os.environ["QT_SCALE_FACTOR"] = f"{dpr:g}"


def main() -> int:
    global app
    out_dir = Path(sys.argv[1]).resolve() if len(sys.argv) > 1 else SCREENSHOT_DIR.resolve()
    out_dir.mkdir(parents=True, exist_ok=True)
    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
    isolation = _isolate_environment()
    _configure_offscreen_screen(isolation, float(os.environ.get("BLITZTEXT_SHOT_DPR", "2")))
    app = QApplication(sys.argv)
    # Wie im echten App-Start (blitztext_linux.main): zentrales App-Theme,
    # damit die Screenshots die tatsaechliche Produkt-Optik zeigen.
    theme.apply_theme(app)
    for lang in ("en", "de"):
        print(f"Generating assets for {lang} …")
        _render_language_set(out_dir, lang)
    print("Done.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

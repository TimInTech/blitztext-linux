"""Unit-Tests für die reinen Hilfsfunktionen aus ``scripts/_make_demo_gif.py``.

Das Skript ist ein manuell ausgeführter Asset-Generator (README-Demo als GIF,
MP4 und WebM) und kein Teil der ausgelieferten App. Getestet werden die
deterministischen Teile ohne Qt und ohne ffmpeg:

* Easing, Zeitleiste und Szenen-Zuordnung
* Bild-Helfer (Deckkraft, Maske, Schatten, Überblendung, Wischblende)
* Fenster-Platzierung inkl. Kamerafahrt im Prompt-Fenster
* ``render_frame``/``iter_frames`` mit Platzhalter-Fenstern statt echter Grabs
* die ffmpeg-Befehle (zweistufige Palette, H.264/VP9 mit yuv420p)

``scripts/`` ist kein Package; das Modul wird daher per ``importlib`` über den
Dateipfad geladen. Ein reiner Import erzeugt keine ``QApplication``.
"""
from __future__ import annotations

import importlib.util
from itertools import pairwise
from pathlib import Path

import pytest

# Pillow ist eine reine Dev-/Tooling-Abhängigkeit (siehe requirements-dev.txt).
pytest.importorskip("PIL")

from PIL import Image, ImageChops, ImageDraw, ImageStat

_MODULE_PATH = Path(__file__).resolve().parent.parent / "scripts" / "_make_demo_gif.py"


def _load_module():
    spec = importlib.util.spec_from_file_location("_make_demo_gif_under_test", _MODULE_PATH)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


demo = _load_module()


# --------------------------------------------------------------------------- #
# Easing und Zeitleiste
# --------------------------------------------------------------------------- #
@pytest.mark.parametrize("ease", [demo.ease_out, demo.ease_in_out])
def test_easing_starts_at_zero_ends_at_one_and_is_monotonic(ease):
    values = [ease(i / 50) for i in range(51)]

    assert values[0] == pytest.approx(0.0, abs=1e-6)
    assert values[-1] == pytest.approx(1.0, abs=1e-6)
    assert all(b >= a - 1e-9 for a, b in pairwise(values))


def test_ease_out_responds_fast_at_the_start():
    # Starkes Ease-out: nach 20 % der Zeit ist mehr als die Hälfte des Wegs geschafft.
    assert demo.ease_out(0.2) > 0.5


def test_easing_clamps_out_of_range_input():
    assert demo.ease_out(-1.0) == pytest.approx(0.0, abs=1e-6)
    assert demo.ease_out(2.0) == pytest.approx(1.0, abs=1e-6)


def test_progress_is_clamped_and_linear():
    assert demo.progress(-10, 0, 100) == 0.0
    assert demo.progress(50, 0, 100) == pytest.approx(0.5)
    assert demo.progress(500, 0, 100) == 1.0
    assert demo.progress(5, 10, 0) == 0.0
    assert demo.progress(10, 10, 0) == 1.0


def test_timeline_fits_the_storyboard_length():
    # Kurz genug für eine README, lang genug zum Lesen.
    assert 15_000 <= demo.total_ms() <= 18_500
    assert demo.frame_count() == round(demo.total_ms() * demo.FPS / 1000)


def test_scene_at_maps_loop_time_to_scene_and_local_time():
    first, first_ms = demo.TIMELINE[0]
    second, _ = demo.TIMELINE[1]

    assert demo.scene_at(0) == (first, 0)
    assert demo.scene_at(first_ms + 25) == (second, 25)
    assert demo.scene_at(demo.total_ms() + 1000)[0] == demo.TIMELINE[-1][0]


def test_speech_level_stays_in_range_and_moves():
    levels = [demo.speech_level(ms) for ms in range(0, 3200, 40)]

    assert all(0.0 <= level <= 1.0 for level in levels)
    assert max(levels) - min(levels) > 0.3


# --------------------------------------------------------------------------- #
# Bild-Helfer
# --------------------------------------------------------------------------- #
def test_wrap_words_keeps_every_word():
    draw = ImageDraw.Draw(Image.new("RGBA", (10, 10)))
    font = demo._font(20)
    text = "the quick brown fox jumps over the lazy dog repeatedly today"

    lines = demo.wrap_words(draw, text, font, width=160)

    assert len(lines) >= 2
    assert " ".join(lines) == text


def test_wrap_words_empty_text_returns_no_lines():
    draw = ImageDraw.Draw(Image.new("RGBA", (10, 10)))

    assert demo.wrap_words(draw, "", demo._font(20), width=80) == []


def test_with_opacity_scales_alpha_only():
    image = Image.new("RGBA", (4, 4), (200, 100, 50, 200))

    half = demo.with_opacity(image, 0.5)

    assert half.getpixel((0, 0)) == (200, 100, 50, 100)
    assert demo.with_opacity(image, 1.0) is image


def test_rounded_mask_is_transparent_in_corners_and_opaque_inside():
    mask = demo.rounded_mask((80, 60), radius=16)

    assert mask.size == (80, 60)
    assert mask.getpixel((0, 0)) < 40
    assert mask.getpixel((40, 30)) == 255


def test_drop_shadow_is_larger_than_window_and_offset_outward():
    shadow, offset = demo.drop_shadow((200, 120), radius=12, blur=20)

    assert shadow.width > 200 and shadow.height > 120
    assert offset[0] < 0 and offset[1] < 0
    assert shadow.getchannel("A").getextrema()[1] > 0


def test_blend_and_wipe_interpolate_between_states():
    black = Image.new("RGBA", (20, 40), (0, 0, 0, 255))
    white = Image.new("RGBA", (20, 40), (255, 255, 255, 255))

    assert demo.blend_images(black, white, 0) is black
    assert demo.blend_images(black, white, 1) is white
    assert 100 < demo.blend_images(black, white, 0.5).getpixel((0, 0))[0] < 155
    half = demo.wipe_images(black, white, 0.5)
    # Oben schon aufgedeckt, unten noch der alte Zustand.
    assert half.getpixel((10, 0))[0] == 255
    assert half.getpixel((10, 39))[0] == 0


def test_background_has_canvas_size_and_a_lighter_centre():
    bg = demo.background()

    assert bg.size == demo.CANVAS_SIZE
    centre = sum(bg.getpixel((demo.CANVAS_SIZE[0] // 2, demo.CANVAS_SIZE[1] // 2))[:3])
    corner = sum(bg.getpixel((0, 0))[:3])
    assert centre > corner


def test_background_has_no_blue_cast():
    # Neutral-warmes Anthrazit wie die App, kein Blau mehr.
    bg = demo.background().convert("RGB")
    for xy in ((0, 0), (960, 540), (1900, 1060)):
        r, _, b = bg.getpixel(xy)
        assert b - r <= 8


# --------------------------------------------------------------------------- #
# Platzierung
# --------------------------------------------------------------------------- #
def test_main_box_is_centred_with_configured_height():
    image = Image.new("RGBA", (232, 243))

    x0, y0, x1, y1 = demo.main_box(image)

    assert y1 - y0 == pytest.approx(demo.MAIN_HEIGHT)
    assert (x0 + x1) / 2 == pytest.approx(demo.CANVAS_SIZE[0] / 2)


def test_prompt_box_zooms_in_and_keeps_the_aspect_ratio():
    image = Image.new("RGBA", (746, 500))

    start = demo.prompt_box(image, 0.0)
    end = demo.prompt_box(image, 1.0)

    def aspect(box):
        return (box[2] - box[0]) / (box[3] - box[1])

    assert end[3] - end[1] == pytest.approx((start[3] - start[1]) * demo.PROMPT_ZOOM)
    assert aspect(start) == pytest.approx(aspect(end))
    assert end[3] <= demo.CANVAS_SIZE[1]  # the copy button stays in view


def test_sub_box_maps_fractions_into_the_window():
    assert demo.sub_box((100, 100, 300, 200), (0.5, 0.5, 1.0, 1.0)) == (200, 150, 300, 200)


def test_window_body_finds_the_opaque_area():
    image = Image.new("RGBA", (100, 100), (0, 0, 0, 0))
    ImageDraw.Draw(image).rectangle((10, 20, 89, 79), fill=(30, 30, 30, 255))

    assert demo.window_body(image) == pytest.approx((0.1, 0.2, 0.9, 0.8))


# --------------------------------------------------------------------------- #
# Frames
# --------------------------------------------------------------------------- #
class _FakeGrabs:
    """Qt-freie Platzhalter für die echten Fenster-Grabs; merkt sich die Aufrufe."""

    main_prompt_button = (0.6, 0.8, 0.75, 0.95)
    prompt_generate = (0.8, 0.5, 0.95, 0.56)
    prompt_copy = (0.8, 0.9, 0.95, 0.96)

    def __init__(self):
        self.calls: set[str] = set()
        self._main = Image.new("RGBA", (232 * 2, 243 * 2), (36, 39, 43, 255))
        self._prompt = Image.new("RGBA", (746 * 2, 500 * 2), (27, 29, 32, 255))

    def _main_image(self, name):
        self.calls.add(name)
        return self._main

    def _prompt_image(self, name):
        self.calls.add(name)
        return self._prompt

    def main_idle(self, prompt_down=False):
        return self._main_image("main_idle")

    def main_recording(self, elapsed_ms):
        return self._main_image("main_recording")

    def main_transcribing(self, elapsed_ms):
        return self._main_image("main_transcribing")

    def main_result(self):
        return self._main_image("main_result")

    def prompt_ready(self, generate_down=False):
        return self._prompt_image("prompt_ready")

    def prompt_busy(self, fraction):
        return self._prompt_image("prompt_busy")

    def prompt_result(self, copy_down=False):
        return self._prompt_image("prompt_result")

    def prompt_copied(self):
        return self._prompt_image("prompt_copied")


@pytest.mark.parametrize("lang", ["en", "de"])
def test_render_frame_covers_every_scene_at_canvas_size(lang):
    grabs = _FakeGrabs()
    ctx = demo._Ctx(demo.LANG_COPY[lang], grabs)
    start = 0
    for name, duration in demo.TIMELINE:
        for local in (0, duration / 2, duration - 1):
            assert demo.render_frame(ctx, start + local).size == demo.CANVAS_SIZE, name
        start += duration

    # Jeder Fensterzustand der Storyboard-Kette wird tatsächlich gezeigt.
    assert grabs.calls == {"main_idle", "main_recording", "main_transcribing", "main_result",
                           "prompt_ready", "prompt_busy", "prompt_result", "prompt_copied"}


def test_loop_end_matches_loop_start():
    # Nahtlose Schleife: der letzte Frame entspricht (fast) dem ersten.
    ctx = demo._Ctx(demo.LANG_COPY["de"], _FakeGrabs())
    first = demo.render_frame(ctx, 0).convert("L")
    last = demo.render_frame(ctx, demo.total_ms() - 1).convert("L")

    assert ImageStat.Stat(ImageChops.difference(first, last)).mean[0] < 1.0


def test_iter_frames_yields_frame_count_frames():
    count = sum(1 for _ in demo.iter_frames("en", _FakeGrabs(), fps=2))

    assert count == demo.frame_count(fps=2)


@pytest.mark.parametrize("lang", ["en", "de"])
def test_copy_is_complete_for_both_languages(lang):
    for key in ("hotkey", "hint", "spoken", "typed", "transcribing", "pasted", "prompt_key",
                "prompt_hint", "prompt_result", "prompt_model"):
        assert demo.LANG_COPY[lang][key].strip()


# --------------------------------------------------------------------------- #
# Encoding und Ausgabeordner
# --------------------------------------------------------------------------- #
def test_gif_filter_uses_lanczos_and_a_two_pass_palette():
    graph = demo.gif_filter()

    assert f"scale={demo.GIF_WIDTH}:-1:flags=lanczos" in graph
    assert "palettegen" in graph and "paletteuse" in graph
    assert f"fps={demo.GIF_FPS}" in graph


def test_ffmpeg_commands_produce_web_friendly_videos(tmp_path):
    commands = demo.ffmpeg_commands(tmp_path / "master.mkv", tmp_path / "demo-en")

    assert set(commands) == {"gif", "mp4", "webm"}
    mp4 = commands["mp4"]
    assert "libx264" in mp4 and "yuv420p" in mp4 and "+faststart" in mp4
    assert mp4[-1].endswith("demo-en.mp4")
    assert "libvpx-vp9" in commands["webm"] and commands["webm"][-1].endswith("demo-en.webm")
    assert commands["gif"][-1].endswith("demo-en.gif")


def test_checked_output_dir_rejects_paths_outside_checkout(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)

    assert demo._checked_output_dir(None, Path("docs")) == (tmp_path / "docs").resolve()
    assert demo._checked_output_dir(str(tmp_path / "out"), Path("docs")) == (tmp_path / "out").resolve()
    with pytest.raises(SystemExit):
        demo._checked_output_dir("/etc", Path("docs"))
    with pytest.raises(SystemExit):
        demo._checked_output_dir("bad\x01dir", Path("docs"))

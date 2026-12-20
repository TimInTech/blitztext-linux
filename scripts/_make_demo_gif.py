"""Render the README demo of Blitztext Linux (GIF, MP4 and WebM).

The demo shows only the real product: the actual PyQt6 main window and prompt
window are rendered offscreen and grabbed frame by frame, the way
``scripts/_make_screenshots.py`` grabs the static README screenshots. The
recording waves, the processing ring, the result card and the prompt window
states are the app's own widgets, driven step by step.

Storyboard (about 18 s, loops seamlessly; videos 25 fps, GIF 20 fps):

1. Ready window, caption "hold Alt and speak".
2. Recording: live gold waves, timer, the spoken sentence as a subtitle.
3. Transcribing: the processing ring turns.
4. The app's result card plus a small "pasted" toast.
5. Prompt button (Ctrl+P) is pressed.
6. The prompt window takes over, generates, the camera eases in, the prompt is
   copied. Then the loop fades back to step 1.

Every frame is composed on a 1920×1080 canvas (2× the GIF) and downscaled by
ffmpeg with Lanczos. The GIF uses a two-pass palette; MP4 (H.264) and WebM
(VP9) are written for the website.

The hotkey shown is the default configuration: the standard Blitztext
workflow is triggered by holding the left Alt key (``transcription_hotkey:
KEY_LEFTALT``, ``hotkey_mode: hold`` — see ``app/config.py``).

Usage:
    PYTHONPATH=. .venv/bin/python scripts/_make_demo_gif.py [gif_dir] [--web-dir DIR]

Defaults: GIFs to ``docs/screenshots/linux``; GIF copies, MP4 and WebM to
``website/public/screenshots``. Rendering always runs offscreen with a
throwaway HOME, so no real configuration, history or key is read.
"""
from __future__ import annotations

import argparse
import json
import math
import os
import shutil
import subprocess
import sys
import tempfile
import threading
import time
from collections import OrderedDict
from collections.abc import Callable, Iterator
from functools import cache, lru_cache
from pathlib import Path
from types import SimpleNamespace
from typing import Protocol

from PIL import Image, ImageChops, ImageDraw, ImageFilter, ImageFont

SCREENSHOT_DIR = Path("docs/screenshots/linux")
WEB_DIR = Path("website/public/screenshots")

# Frames are composed at 2× and downscaled once at the end.
CANVAS_SIZE = (1920, 1080)
GIF_WIDTH = 960
GIF_FPS = 20  # the GIF drops every fifth frame; the videos keep 25 fps
VIDEO_WIDTH = 1280
FPS = 25
# Window grabs are rendered at this device pixel ratio and only ever scaled down.
GRAB_DPR = 4

# App palette (app/theme.py).
GOLD_500 = (214, 178, 96)
GOLD_400 = (230, 200, 120)
GOLD_300 = (244, 221, 160)
SURFACE_RAISED = (44, 48, 53)
LINE = (59, 64, 71)
TEXT = (242, 241, 237)
TEXT_DIM = (186, 184, 177)
BG_CENTER = (35, 37, 41)
BG_EDGE = (11, 12, 14)

MAIN_HEIGHT = 720  # main window on the 2× canvas, including its own shadow margin
MAIN_TOP = 96
CAPTION_Y = 900  # vertical centre of captions and toasts below the main window
PROMPT_HEIGHT = 900  # prompt window height on the 2× canvas before the camera move
PROMPT_ZOOM = 1.3
PROMPT_RADIUS = 22

# Strong ease-out / ease-in-out (cubic-bezier) for UI motion.
EASE_OUT = (0.23, 1.0, 0.32, 1.0)
EASE_IN_OUT = (0.77, 0.0, 0.175, 1.0)

# Scene lengths in milliseconds; the sum is the loop length.
TIMELINE: tuple[tuple[str, int], ...] = (
    ("ready", 1600),
    ("recording", 3200),
    ("transcribing", 1400),
    ("result", 2400),
    ("prompt_cue", 1400),
    ("to_prompt", 360),
    ("prompt_ready", 1000),
    ("prompt_busy", 1300),
    ("prompt_reveal", 520),
    ("prompt_hold", 2500),
    ("prompt_copy", 1900),
    ("outro", 320),
)

LANG_COPY = {
    "en": {
        "stem": "demo-en",
        "hotkey": "Alt",
        "hint": "hold and speak",
        "spoken": "“Find out why the login fails with special characters in the password. Reproduce it first.”",
        "typed": "Find out why the login fails with special characters in the password. Reproduce it first.",
        "transcribing": "Transcribed locally, on your machine",
        "pasted": "Pasted into the active app",
        "prompt_key": "Ctrl+P",
        "prompt_hint": "turns the dictation into an agent prompt",
        "prompt_result": "Find out why the login fails when the password contains special characters and fix it.\n\n1. Reproduce the bug with a failing test.\n2. Fix the cause in the backend with the smallest possible change.\n3. Run the tests once at the end and report the result.",
        "prompt_model": "gpt-4.1-mini",
    },
    "de": {
        "stem": "demo-de",
        "hotkey": "Alt",
        "hint": "gedrückt halten und sprechen",
        "spoken": "„Finde heraus, warum der Login bei Sonderzeichen im Passwort fehlschlägt. Erst reproduzieren.“",
        "typed": "Finde heraus, warum der Login bei Sonderzeichen im Passwort fehlschlägt. Erst reproduzieren.",
        "transcribing": "Lokal transkribiert, auf deinem Rechner",
        "pasted": "In die aktive Anwendung eingefügt",
        "prompt_key": "Strg+P",
        "prompt_hint": "macht aus dem Diktat einen Agenten-Prompt",
        "prompt_result": "Finde heraus, warum der Login fehlschlägt, wenn das Passwort Sonderzeichen enthält, und behebe es.\n\n1. Reproduziere den Fehler mit einem fehlschlagenden Test.\n2. Behebe die Ursache im Backend mit der kleinstmöglichen Änderung.\n3. Führe die Tests am Ende einmal aus und berichte das Ergebnis.",
        "prompt_model": "gpt-4.1-mini",
    },
}

Box = tuple[float, float, float, float]


# --------------------------------------------------------------------------- #
# Pure helpers (tested without Qt)
# --------------------------------------------------------------------------- #
def cubic_bezier(x1: float, y1: float, x2: float, y2: float) -> Callable[[float], float]:
    """CSS-style ``cubic-bezier`` easing; input is clamped to 0..1."""

    def axis(t: float, a: float, b: float) -> float:
        return 3 * a * (1 - t) ** 2 * t + 3 * b * (1 - t) * t * t + t ** 3

    def ease(x: float) -> float:
        x = min(1.0, max(0.0, x))
        lo, hi = 0.0, 1.0
        for _ in range(40):
            mid = (lo + hi) / 2
            if axis(mid, x1, x2) < x:
                lo = mid
            else:
                hi = mid
        return axis((lo + hi) / 2, y1, y2)

    return ease


ease_out = cubic_bezier(*EASE_OUT)
ease_in_out = cubic_bezier(*EASE_IN_OUT)


def progress(local_ms: float, start_ms: float, duration_ms: float) -> float:
    """Linear progress of a sub-animation inside a scene, clamped to 0..1."""
    if duration_ms <= 0:
        return 1.0 if local_ms >= start_ms else 0.0
    return min(1.0, max(0.0, (local_ms - start_ms) / duration_ms))


def lerp(a: float, b: float, t: float) -> float:
    return a + (b - a) * t


def total_ms(timeline: tuple[tuple[str, int], ...] = TIMELINE) -> int:
    return sum(duration for _, duration in timeline)


def frame_count(timeline: tuple[tuple[str, int], ...] = TIMELINE, fps: int = FPS) -> int:
    return round(total_ms(timeline) * fps / 1000)


def scene_at(t_ms: float, timeline: tuple[tuple[str, int], ...] = TIMELINE) -> tuple[str, float]:
    """Scene name and local time (ms) at loop time ``t_ms``."""
    start = 0
    for name, duration in timeline:
        if t_ms < start + duration:
            return name, t_ms - start
        start += duration
    name, duration = timeline[-1]
    return name, float(duration)


def speech_level(t_ms: float) -> float:
    """Deterministic microphone level (0..1) that looks like natural speech."""
    t = t_ms / 1000
    # Syllables at ~4.6 Hz, grouped into words by a slower envelope, short pauses.
    syllable = abs(math.sin(t * math.pi * 4.6 + 0.4 * math.sin(t * 2.3)))
    words = 0.55 + 0.45 * math.sin(t * 1.9 + 0.8) * math.sin(t * 0.7 + 0.3)
    pause = 0.25 if (t % 1.45) > 1.25 else 1.0
    jitter = 0.08 * math.sin(t * 37.0) * math.sin(t * 11.0)
    return max(0.0, min(1.0, (0.18 + 0.72 * syllable * words + jitter) * pause))


def wrap_words(draw: ImageDraw.ImageDraw, text: str, font, width: int) -> list[str]:
    """Word-wrap ``text`` so every rendered line fits into ``width`` pixels."""
    lines: list[str] = []
    current = ""
    for word in text.split():
        trial = f"{current} {word}".strip()
        if draw.textlength(trial, font=font) <= width or not current:
            current = trial
        else:
            lines.append(current)
            current = word
    if current:
        lines.append(current)
    return lines


def with_opacity(image: Image.Image, opacity: float) -> Image.Image:
    """Copy of an RGBA image with its alpha multiplied by ``opacity``."""
    if opacity >= 1:
        return image
    out = image.copy()
    factor = max(0.0, opacity)
    out.putalpha(out.getchannel("A").point(lambda value: round(value * factor)))
    return out


def rounded_mask(size: tuple[int, int], radius: int) -> Image.Image:
    """Anti-aliased rounded-rectangle mask, drawn at 4× and downsampled."""
    big = Image.new("L", (size[0] * 4, size[1] * 4), 0)
    ImageDraw.Draw(big).rounded_rectangle((0, 0, big.width - 1, big.height - 1), radius=radius * 4, fill=255)
    return big.resize(size, Image.Resampling.LANCZOS)


def drop_shadow(size: tuple[int, int], radius: int, blur: int = 36, offset: int = 22,
                strength: int = 150) -> tuple[Image.Image, tuple[int, int]]:
    """Soft shadow for a rounded window of ``size``; returns the image and its offset."""
    pad = blur * 3
    small = 4  # blur at quarter resolution, then scale up: same look, far cheaper
    w, h = (size[0] + 2 * pad) // small, (size[1] + 2 * pad) // small
    mask = Image.new("L", (w, h), 0)
    ImageDraw.Draw(mask).rounded_rectangle(
        (pad // small, (pad + offset) // small, (pad + size[0]) // small, (pad + offset + size[1]) // small),
        radius=max(1, radius // small), fill=strength)
    mask = mask.filter(ImageFilter.GaussianBlur(blur / small))
    mask = mask.resize((size[0] + 2 * pad, size[1] + 2 * pad), Image.Resampling.BICUBIC)
    shadow = Image.new("RGBA", mask.size, (4, 5, 6, 0))
    shadow.putalpha(mask)
    return shadow, (-pad, -pad)


def scaled_box(box: Box, scale: float) -> Box:
    """``box`` scaled around its centre."""
    x0, y0, x1, y1 = box
    cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
    hw, hh = (x1 - x0) * scale / 2, (y1 - y0) * scale / 2
    return (cx - hw, cy - hh, cx + hw, cy + hh)


def sub_box(window: Box, frac: Box) -> Box:
    """Canvas rectangle of a control given as fractions of its window."""
    x0, y0, x1, y1 = window
    w, h = x1 - x0, y1 - y0
    return (x0 + frac[0] * w, y0 + frac[1] * h, x0 + frac[2] * w, y0 + frac[3] * h)


# --------------------------------------------------------------------------- #
# Drawing
# --------------------------------------------------------------------------- #
def _font(size: int, weight: str = "regular") -> ImageFont.FreeTypeFont | ImageFont.ImageFont:
    names = {
        "regular": ("NotoSans-Regular.ttf", "DejaVuSans.ttf"),
        "medium": ("NotoSans-Medium.ttf", "DejaVuSans.ttf"),
        "semibold": ("NotoSans-SemiBold.ttf", "DejaVuSans-Bold.ttf"),
        "italic": ("NotoSans-Italic.ttf", "DejaVuSans-Oblique.ttf"),
    }[weight]
    for folder in ("/usr/share/fonts/truetype/noto", "/usr/share/fonts/truetype/dejavu"):
        for name in names:
            path = Path(folder) / name
            if path.is_file():
                return ImageFont.truetype(str(path), size=size)
    return ImageFont.load_default()


@cache
def fonts() -> SimpleNamespace:
    return SimpleNamespace(
        caption=_font(30, "medium"),
        key=_font(28, "semibold"),
        spoken=_font(31, "italic"),
        toast=_font(28, "medium"),
    )


@lru_cache(maxsize=1)
def background() -> Image.Image:
    """Calm charcoal vignette with a lighter centre behind the window."""
    gradient = Image.radial_gradient("L").resize((CANVAS_SIZE[0] * 3 // 2, CANVAS_SIZE[1] * 2),
                                                 Image.Resampling.BICUBIC)
    left = (gradient.width - CANVAS_SIZE[0]) // 2
    top = round(gradient.height / 2 - CANVAS_SIZE[1] * 0.44)
    mask = gradient.crop((left, top, left + CANVAS_SIZE[0], top + CANVAS_SIZE[1]))
    mask = mask.point(lambda v: round(255 * min(1.0, (v / 255) ** 1.25 * 1.18)))
    center = Image.new("RGB", CANVAS_SIZE, BG_CENTER)
    edge = Image.new("RGB", CANVAS_SIZE, BG_EDGE)
    return Image.composite(edge, center, mask).convert("RGBA")


_RESIZE_CACHE: OrderedDict = OrderedDict()


def resized(image: Image.Image, size: tuple[int, int]) -> Image.Image:
    """Lanczos resize with a small LRU cache (held scenes reuse the same grab)."""
    if image.size == size:
        return image
    key = (id(image), size)
    hit = _RESIZE_CACHE.get(key)
    if hit is not None and hit[0] is image:
        _RESIZE_CACHE.move_to_end(key)
        return hit[1]
    out = image.resize(size, Image.Resampling.LANCZOS)
    _RESIZE_CACHE[key] = (image, out)
    while len(_RESIZE_CACHE) > 24:
        _RESIZE_CACHE.popitem(last=False)
    return out


def place(canvas: Image.Image, layer: Image.Image, box: Box, opacity: float = 1.0) -> None:
    """Composite ``layer`` scaled into ``box`` (x0, y0, x1, y1) with ``opacity``."""
    if opacity <= 0:
        return
    x0, y0, x1, y1 = box
    size = (max(1, round(x1 - x0)), max(1, round(y1 - y0)))
    layer = with_opacity(resized(layer, size), opacity)
    x, y = round(x0), round(y0)
    # alpha_composite needs a destination inside the canvas: crop what sticks out.
    sx, sy = max(0, -x), max(0, -y)
    ex, ey = min(layer.width, canvas.width - x), min(layer.height, canvas.height - y)
    if ex <= sx or ey <= sy:
        return
    if (sx, sy, ex, ey) != (0, 0, layer.width, layer.height):
        layer = layer.crop((sx, sy, ex, ey))
    canvas.alpha_composite(layer, (x + sx, y + sy))


def _overlay(canvas: Image.Image, painter: Callable[[ImageDraw.ImageDraw], None], opacity: float,
             dy: float = 0.0) -> None:
    """Draw on a transparent layer, then blend it in with opacity and a vertical shift."""
    if opacity <= 0:
        return
    layer = Image.new("RGBA", canvas.size, (0, 0, 0, 0))
    painter(ImageDraw.Draw(layer))
    if round(dy):
        layer = ImageChops.offset(layer, 0, round(dy))
    canvas.alpha_composite(with_opacity(layer, opacity))


def _keycap(draw: ImageDraw.ImageDraw, x: float, cy: float, label: str, pressed: float = 0.0) -> float:
    """Keycap in the app style; ``pressed`` 0..1 sinks it and warms it to gold. Returns its width."""
    f = fonts().key
    w = draw.textlength(label, font=f) + 40
    h = 56
    sink = 3 * pressed
    fill = tuple(round(lerp(SURFACE_RAISED[i], (84, 70, 40)[i], pressed)) for i in range(3))
    outline = tuple(round(lerp(LINE[i], GOLD_500[i], 0.3 + 0.7 * pressed)) for i in range(3))
    # Key base: the visible lower edge of a physical key, hidden when pressed.
    draw.rounded_rectangle((x, cy - h / 2 + 5, x + w, cy + h / 2 + 5), radius=14, fill=(14, 15, 17, 255))
    draw.rounded_rectangle((x, cy - h / 2 + sink, x + w, cy + h / 2 + sink), radius=14,
                           fill=fill + (255,), outline=outline + (255,), width=2)
    draw.text((x + w / 2, cy + sink + 1), label, font=f, fill=GOLD_300 + (255,), anchor="mm")
    return w


def draw_key_caption(canvas: Image.Image, key: str, text: str, opacity: float, pressed: float = 0.0,
                     dy: float = 0.0) -> None:
    """``[key]  text`` centred under the main window."""

    def paint(draw: ImageDraw.ImageDraw) -> None:
        f = fonts().caption
        key_w = draw.textlength(key, font=fonts().key) + 40
        text_w = draw.textlength(text, font=f)
        gap = 22
        x = (CANVAS_SIZE[0] - key_w - gap - text_w) / 2
        _keycap(draw, x, CAPTION_Y, key, pressed)
        draw.text((x + key_w + gap, CAPTION_Y), text, font=f, fill=TEXT_DIM + (255,), anchor="lm")

    _overlay(canvas, paint, opacity, dy)


def draw_text_caption(canvas: Image.Image, text: str, opacity: float, dy: float = 0.0) -> None:
    def paint(draw: ImageDraw.ImageDraw) -> None:
        draw.text((CANVAS_SIZE[0] / 2, CAPTION_Y), text, font=fonts().caption, fill=TEXT_DIM + (255,), anchor="mm")

    _overlay(canvas, paint, opacity, dy)


def draw_spoken(canvas: Image.Image, text: str, reveal: float, opacity: float = 1.0) -> None:
    """Spoken sentence as a subtitle; words fade in one after another at fixed positions."""

    def paint(draw: ImageDraw.ImageDraw) -> None:
        f = fonts().spoken
        lines = wrap_words(draw, text, f, 1180)
        words_total = sum(len(line.split()) for line in lines)
        line_h = 46
        y = CAPTION_Y - (len(lines) - 1) * line_h / 2 + 8
        index = 0
        space = draw.textlength(" ", font=f)
        color = tuple(round(lerp(TEXT_DIM[i], TEXT[i], 0.55)) for i in range(3))
        for line in lines:
            x = (CANVAS_SIZE[0] - draw.textlength(line, font=f)) / 2
            for word in line.split():
                # Each word fades in over the time of ~1.5 words.
                alpha = min(1.0, max(0.0, (reveal * (words_total + 1.5) - index) / 1.5))
                if alpha > 0:
                    draw.text((x, y), word, font=f, fill=color + (round(255 * alpha),), anchor="lm")
                x += draw.textlength(word, font=f) + space
                index += 1
            y += line_h

    _overlay(canvas, paint, opacity)


def draw_toast(canvas: Image.Image, text: str, appear: float, cy: float = CAPTION_Y) -> None:
    """App-style toast: raised charcoal pill, thin gold line, gold check."""
    if appear <= 0:
        return
    e = ease_out(appear)

    def paint(draw: ImageDraw.ImageDraw) -> None:
        f = fonts().toast
        w, h = draw.textlength(text, font=f) + 118, 68
        x0, y0 = (CANVAS_SIZE[0] - w) / 2, cy - h / 2
        draw.rounded_rectangle((x0, y0, x0 + w, y0 + h), radius=h / 2, fill=SURFACE_RAISED + (250,),
                               outline=GOLD_500 + (110,), width=2)
        r = 17
        ccx = x0 + 24 + r
        draw.ellipse((ccx - r, cy - r, ccx + r, cy + r), fill=GOLD_400 + (255,))
        draw.line(((ccx - 8, cy + 1), (ccx - 2, cy + 7), (ccx + 9, cy - 6)), fill=(27, 29, 32, 255),
                  width=4, joint="curve")
        draw.text((ccx + r + 18, cy + 1), text, font=f, fill=TEXT + (255,), anchor="lm")

    _overlay(canvas, paint, e, dy=lerp(14, 0, e))


def draw_press_ring(canvas: Image.Image, box: Box, t: float) -> None:
    """Soft gold ring that confirms a click on ``box`` (t: 0..1 over the press)."""
    if t <= 0 or t >= 1:
        return
    grow = ease_out(t)
    alpha = round(190 * (1 - t) ** 1.6)
    pad = lerp(4, 16, grow)
    x0, y0, x1, y1 = box

    def paint(draw: ImageDraw.ImageDraw) -> None:
        draw.rounded_rectangle((x0 - pad, y0 - pad, x1 + pad, y1 + pad), radius=16 + pad,
                               outline=GOLD_300 + (alpha,), width=3)

    _overlay(canvas, paint, 1.0)


def blend_images(a: Image.Image, b: Image.Image, t: float) -> Image.Image:
    """Crossfade two RGBA window images (``a`` is resized to ``b`` if needed)."""
    if t <= 0:
        return a
    if t >= 1:
        return b
    if a.size != b.size:
        a = a.resize(b.size, Image.Resampling.LANCZOS)
    return Image.blend(a, b, t)


def wipe_images(a: Image.Image, b: Image.Image, t: float, feather: float = 0.18) -> Image.Image:
    """Reveal ``b`` over ``a`` from top to bottom with a soft feathered edge."""
    if t <= 0:
        return a
    if t >= 1:
        return b
    h = b.height
    edge = lerp(-feather, 1.0, t) * h
    span = max(1.0, feather * h)
    column = Image.new("L", (1, h))
    column.putdata([round(255 * min(1.0, max(0.0, (edge + span - y) / span))) for y in range(h)])
    return Image.composite(b, a, column.resize(b.size))


# --------------------------------------------------------------------------- #
# Window placement
# --------------------------------------------------------------------------- #
class Grabs(Protocol):
    """Real window images (GRAB_DPR resolution) plus control geometry.

    Geometry boxes are fractions (0..1) of the respective window image.
    Calls arrive in timeline order, so implementations may advance state.
    A negative time or fraction asks for the last image of that state again.
    """

    main_prompt_button: Box
    prompt_generate: Box
    prompt_copy: Box

    def main_idle(self, prompt_down: bool = False) -> Image.Image: ...
    def main_recording(self, elapsed_ms: float) -> Image.Image: ...
    def main_transcribing(self, elapsed_ms: float) -> Image.Image: ...
    def main_result(self) -> Image.Image: ...
    def prompt_ready(self, generate_down: bool = False) -> Image.Image: ...
    def prompt_busy(self, fraction: float) -> Image.Image: ...
    def prompt_result(self, copy_down: bool = False) -> Image.Image: ...
    def prompt_copied(self) -> Image.Image: ...


_BODY_CACHE: dict = {}


def window_body(image: Image.Image) -> Box:
    """Opaque body of a translucent window grab, as fractions of the image."""
    if image.size not in _BODY_CACHE:
        solid = image.getchannel("A").point(lambda value: 255 if value > 240 else 0)
        x0, y0, x1, y1 = solid.getbbox() or (0, 0, image.width, image.height)
        _BODY_CACHE[image.size] = (x0 / image.width, y0 / image.height, x1 / image.width, y1 / image.height)
    return _BODY_CACHE[image.size]


def place_main(canvas: Image.Image, image: Image.Image, box: Box, opacity: float = 1.0) -> None:
    """Main window with a soft drop shadow under its opaque body."""
    if opacity <= 0:
        return
    body = sub_box(box, window_body(image))
    size = (max(1, round(body[2] - body[0])), max(1, round(body[3] - body[1])))
    shadow, (ox, oy) = _main_shadow_for(size)
    place(canvas, shadow, (body[0] + ox, body[1] + oy, body[0] + ox + shadow.width, body[1] + oy + shadow.height),
          opacity)
    place(canvas, image, box, opacity)


@lru_cache(maxsize=16)
def _main_shadow_for(size: tuple[int, int]) -> tuple[Image.Image, tuple[int, int]]:
    return drop_shadow(size, round(size[0] * 0.07), blur=40, offset=26, strength=170)


def main_box(image: Image.Image, scale: float = 1.0) -> Box:
    w = image.width * MAIN_HEIGHT / image.height
    box = ((CANVAS_SIZE[0] - w) / 2, MAIN_TOP, (CANVAS_SIZE[0] + w) / 2, MAIN_TOP + MAIN_HEIGHT)
    return scaled_box(box, scale) if scale != 1 else box


def prompt_box(image: Image.Image, zoom: float = 0.0) -> Box:
    """Prompt window rectangle; ``zoom`` 0..1 eases from full view to the result close-up."""
    w0 = image.width * PROMPT_HEIGHT / image.height
    top0 = (CANVAS_SIZE[1] - PROMPT_HEIGHT) / 2 - 10
    start = ((CANVAS_SIZE[0] - w0) / 2, top0, (CANVAS_SIZE[0] + w0) / 2, top0 + PROMPT_HEIGHT)
    w1, h1 = w0 * PROMPT_ZOOM, PROMPT_HEIGHT * PROMPT_ZOOM
    bottom = CANVAS_SIZE[1] - 44
    end = ((CANVAS_SIZE[0] - w1) / 2, bottom - h1, (CANVAS_SIZE[0] + w1) / 2, bottom)
    return (lerp(start[0], end[0], zoom), lerp(start[1], end[1], zoom),
            lerp(start[2], end[2], zoom), lerp(start[3], end[3], zoom))


@lru_cache(maxsize=48)
def _mask_for(size: tuple[int, int]) -> Image.Image:
    return rounded_mask(size, round(PROMPT_RADIUS * size[1] / PROMPT_HEIGHT))


@lru_cache(maxsize=48)
def _shadow_for(size: tuple[int, int]) -> tuple[Image.Image, tuple[int, int]]:
    return drop_shadow(size, round(PROMPT_RADIUS * size[1] / PROMPT_HEIGHT))


def place_prompt(canvas: Image.Image, image: Image.Image, box: Box, opacity: float = 1.0) -> None:
    """Prompt window with rounded corners and a soft drop shadow."""
    if opacity <= 0:
        return
    size = (max(1, round(box[2] - box[0])), max(1, round(box[3] - box[1])))
    shadow, (ox, oy) = _shadow_for(size)
    place(canvas, shadow, (box[0] + ox, box[1] + oy, box[0] + ox + shadow.width, box[1] + oy + shadow.height),
          opacity)
    window = resized(image, size).copy()
    window.putalpha(ImageChops.multiply(window.getchannel("A"), _mask_for(size)))
    place(canvas, window, (box[0], box[1], box[0] + size[0], box[1] + size[1]), opacity)


# --------------------------------------------------------------------------- #
# Frames
# --------------------------------------------------------------------------- #
class _Ctx:
    """Copy and window grabs of the language being rendered."""

    def __init__(self, copy: dict, grabs: Grabs) -> None:
        self.copy = copy
        self.grabs = grabs


def _ready(ctx: _Ctx, local: float, canvas: Image.Image) -> None:
    image = ctx.grabs.main_idle()
    place_main(canvas, image, main_box(image))
    pressed = ease_out(progress(local, 1400, 140))
    draw_key_caption(canvas, ctx.copy["hotkey"], ctx.copy["hint"], 1.0, pressed)


def render_frame(ctx: _Ctx, t_ms: float) -> Image.Image:
    """One 2× canvas frame at loop time ``t_ms``."""
    canvas = background().copy()
    scene, local = scene_at(t_ms)
    g, copy = ctx.grabs, ctx.copy

    if scene == "ready":
        _ready(ctx, local, canvas)

    elif scene == "recording":
        image = g.main_recording(local)
        if local < 200:
            image = blend_images(g.main_idle(), image, ease_out(local / 200))
        place_main(canvas, image, main_box(image))
        out = ease_out(progress(local, 0, 220))
        draw_key_caption(canvas, copy["hotkey"], copy["hint"], 1 - out, 1.0, dy=-10 * out)
        draw_spoken(canvas, copy["spoken"], progress(local, 260, 2650), ease_out(progress(local, 160, 260)))

    elif scene == "transcribing":
        image = g.main_transcribing(local)
        if local < 200:
            image = blend_images(g.main_recording(-1), image, ease_out(local / 200))
        place_main(canvas, image, main_box(image))
        draw_spoken(canvas, copy["spoken"], 1.0, 1 - ease_out(progress(local, 0, 220)))
        fade = ease_out(progress(local, 120, 280))
        draw_text_caption(canvas, copy["transcribing"], fade, dy=lerp(10, 0, fade))

    elif scene == "result":
        image = g.main_result()
        if local < 260:
            image = blend_images(g.main_transcribing(-1), image, ease_out(local / 260))
        place_main(canvas, image, main_box(image))
        draw_text_caption(canvas, copy["transcribing"], 1 - ease_out(progress(local, 0, 200)))
        draw_toast(canvas, copy["pasted"], progress(local, 160, 320))

    elif scene == "prompt_cue":
        image = g.main_idle(prompt_down=760 <= local < 920)
        if local < 240:
            image = blend_images(g.main_result(), image, ease_out(local / 240))
        box = main_box(image)
        place_main(canvas, image, box)
        draw_press_ring(canvas, sub_box(box, g.main_prompt_button), progress(local, 760, 520))
        draw_toast(canvas, copy["pasted"], 1 - progress(local, 0, 200))
        fade = ease_out(progress(local, 160, 300))
        pressed = ease_out(progress(local, 760, 120)) * (1 - progress(local, 920, 160))
        draw_key_caption(canvas, copy["prompt_key"], copy["prompt_hint"], fade, pressed, dy=lerp(10, 0, fade))

    elif scene == "to_prompt":
        out = ease_out(progress(local, 0, 220))
        image = g.main_idle()
        place_main(canvas, image, main_box(image, lerp(1.0, 0.94, out)), 1 - out)
        draw_key_caption(canvas, copy["prompt_key"], copy["prompt_hint"], 1 - out)
        enter = ease_out(progress(local, 40, 300))
        prompt = g.prompt_ready()
        place_prompt(canvas, prompt, scaled_box(prompt_box(prompt), lerp(0.96, 1.0, enter)), enter)

    elif scene == "prompt_ready":
        prompt = g.prompt_ready(generate_down=640 <= local < 800)
        box = prompt_box(prompt)
        place_prompt(canvas, prompt, box)
        draw_press_ring(canvas, sub_box(box, g.prompt_generate), progress(local, 640, 520))

    elif scene == "prompt_busy":
        # Indeterminate in the app; a calm, eased fill reads better in a short loop.
        prompt = g.prompt_busy(0.92 * ease_out(progress(local, 0, 1300)))
        place_prompt(canvas, prompt, prompt_box(prompt))

    elif scene == "prompt_reveal":
        result = g.prompt_result()
        box = prompt_box(result, ease_in_out(progress(local, 60, 420)))
        size = (round(box[2] - box[0]), round(box[3] - box[1]))
        image = wipe_images(resized(g.prompt_busy(-1), size), resized(result, size),
                            ease_out(progress(local, 0, 320)))
        place_prompt(canvas, image, box)

    elif scene == "prompt_hold":
        prompt = g.prompt_result()
        place_prompt(canvas, prompt, prompt_box(prompt, 1.0))

    elif scene == "prompt_copy":
        if local < 170:
            prompt = g.prompt_result(copy_down=True)
        else:
            prompt = blend_images(g.prompt_result(), g.prompt_copied(), ease_out(progress(local, 170, 200)))
        box = prompt_box(prompt, 1.0)
        place_prompt(canvas, prompt, box)
        draw_press_ring(canvas, sub_box(box, g.prompt_copy), progress(local, 0, 520))

    elif scene == "outro":
        out = ease_out(progress(local, 0, 220))
        prompt = g.prompt_copied()
        place_prompt(canvas, prompt, scaled_box(prompt_box(prompt, 1.0), lerp(1.0, 0.97, out)), 1 - out)
        start = background().copy()
        _ready(ctx, 0, start)
        canvas = Image.blend(canvas, start, ease_out(progress(local, 40, 260)))

    return canvas


def iter_frames(lang: str, grabs: Grabs, fps: int = FPS) -> Iterator[Image.Image]:
    """All 2× frames of one language, in order."""
    ctx = _Ctx(LANG_COPY[lang], grabs)
    for index in range(frame_count(fps=fps)):
        yield render_frame(ctx, index * 1000 / fps)


# --------------------------------------------------------------------------- #
# Encoding
# --------------------------------------------------------------------------- #
def gif_filter(width: int = GIF_WIDTH, fps: int = GIF_FPS) -> str:
    """Lanczos downscale plus a two-pass global palette; dither only where pixels change."""
    return (
        f"fps={fps},scale={width}:-1:flags=lanczos+accurate_rnd+full_chroma_int,split[a][b];"
        "[a]palettegen=max_colors=256:stats_mode=full:reserve_transparent=0[p];"
        "[b][p]paletteuse=dither=sierra2_4a:diff_mode=rectangle"
    )


def ffmpeg_commands(master: Path, stem: Path) -> dict[str, list[str]]:
    """ffmpeg command lines for the GIF, MP4 and WebM derived from the lossless master."""
    base = ["ffmpeg", "-y", "-loglevel", "error", "-i", str(master)]
    scale = f"scale={VIDEO_WIDTH}:-2:flags=lanczos+accurate_rnd+full_chroma_int"
    return {
        "gif": [*base, "-filter_complex", gif_filter(), "-loop", "0", str(stem.with_suffix(".gif"))],
        "mp4": [*base, "-vf", scale, "-c:v", "libx264", "-preset", "slow", "-crf", "20", "-tune", "animation",
                "-pix_fmt", "yuv420p", "-movflags", "+faststart", "-an", str(stem.with_suffix(".mp4"))],
        "webm": [*base, "-vf", scale, "-c:v", "libvpx-vp9", "-crf", "34", "-b:v", "0", "-row-mt", "1",
                 "-deadline", "good", "-cpu-used", "2", "-pix_fmt", "yuv420p", "-an",
                 str(stem.with_suffix(".webm"))],
    }


def encode(frames: Iterator[Image.Image], stem: Path, fps: int = FPS, keep_master: bool = False) -> dict[str, Path]:
    """Stream frames into a lossless master, then derive GIF, MP4 and WebM."""
    if shutil.which("ffmpeg") is None:
        raise SystemExit("ffmpeg is required to render the demo")
    master = stem.with_suffix(".master.mkv")
    writer = subprocess.Popen(
        ["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24",
         "-s", f"{CANVAS_SIZE[0]}x{CANVAS_SIZE[1]}", "-r", str(fps), "-i", "-",
         "-c:v", "libx264rgb", "-qp", "0", "-preset", "ultrafast", str(master)],
        stdin=subprocess.PIPE,
    )
    assert writer.stdin is not None
    try:
        for frame in frames:
            writer.stdin.write(frame.convert("RGB").tobytes())
    finally:
        writer.stdin.close()
        if writer.wait() != 0:
            raise SystemExit("ffmpeg master encode failed")
    outputs = {}
    for kind, command in ffmpeg_commands(master, stem).items():
        subprocess.run(command, check=True, timeout=900)
        outputs[kind] = stem.with_suffix(f".{kind}")
    if not keep_master:
        master.unlink(missing_ok=True)
    return outputs


# --------------------------------------------------------------------------- #
# Qt side (real windows)
# --------------------------------------------------------------------------- #
def _qt_grab(window) -> Image.Image:
    """Grab a widget through a temporary PNG so device-pixel-ratio pixels are kept."""
    with tempfile.NamedTemporaryFile(suffix=".png", delete=False) as handle:
        tmp = Path(handle.name)
    try:
        window.grab().save(str(tmp))
        image = Image.open(tmp).convert("RGBA")
        image.load()
    finally:
        tmp.unlink(missing_ok=True)
    return image


def _fraction_box(widget, window) -> Box:
    from PyQt6.QtCore import QPoint

    top_left = widget.mapTo(window, QPoint(0, 0))
    return (top_left.x() / window.width(), top_left.y() / window.height(),
            (top_left.x() + widget.width()) / window.width(), (top_left.y() + widget.height()) / window.height())


class _BlockingPromptService:
    """Prompt-generator stand-in that answers on demand; never contacts a provider."""

    def __init__(self, copy: dict) -> None:
        self.model = copy["prompt_model"]
        self.release = threading.Event()
        self._answer = copy["prompt_result"]

    def is_available(self) -> bool:
        return True

    def rewrite_raw(self, *args, **kwargs) -> str:
        self.release.wait(timeout=60)
        return self._answer


class QtGrabs:
    """Drives the real MainWindow and PromptWindow through the storyboard."""

    def __init__(self, lang: str) -> None:
        from PyQt6.QtGui import QTextCursor
        from PyQt6.QtWidgets import QApplication

        from app import theme
        from app.config import BlitztextConfig
        from app.i18n import set_language
        from app.main_window import MainWindow
        from app.prompt_window import PromptWindow

        self._app = QApplication.instance()
        assert self._app is not None, "QApplication must exist before grabbing"
        theme.apply_theme(self._app)
        set_language(lang)
        self.copy = LANG_COPY[lang]

        def noop(*_args, **_kwargs):
            return None

        main_controller = SimpleNamespace(
            gui_toggle_recording=noop, gui_discard=noop, set_dictation_mode=noop,
            show_compose_window=noop, show_custom_prompt=noop, show_history_panel=noop,
            show_settings_dialog=noop, show_tts_window=noop, main_window_preset_changed=noop,
            show_prompt_window=noop,
        )
        self.main = MainWindow(main_controller)
        self.main.show()
        self._main_state = ""
        self._idle_cache: dict = {}
        self._last_recording: Image.Image | None = None
        self._last_transcribing: Image.Image | None = None
        self._result: Image.Image | None = None
        self._settle()
        self.main_prompt_button = _fraction_box(self.main._btn_prompt, self.main)

        self._service = _BlockingPromptService(self.copy)
        config = BlitztextConfig(config_dir=Path(tempfile.mkdtemp(prefix="blitztext-demo-cfg-")))
        config.llm_provider = "openai"
        prompt_controller = SimpleNamespace(
            config=config, llm_service=self._service, last_dictation=self.copy["typed"], state="IDLE",
            toggle_prompt_recording=noop, show_settings_dialog=noop,
        )
        self.prompt = PromptWindow(prompt_controller)
        self.prompt.resize(746, 500)
        self.prompt.open_task()  # prefills the last dictation, like the real prompt button
        self.prompt.input.moveCursor(QTextCursor.MoveOperation.End)
        # A frozen text cursor would look like a glitch in a loop.
        self.prompt.input.setCursorWidth(0)
        self.prompt.output.setCursorWidth(0)
        self._settle()
        self.prompt_generate = _fraction_box(self.prompt.generate, self.prompt)
        self.prompt_copy = _fraction_box(self.prompt.copy, self.prompt)
        self._prompt_stage = "ready"
        self._prompt_cache: dict = {}
        self._last_busy: Image.Image | None = None

    def _settle(self, cycles: int = 8) -> None:
        for _ in range(cycles):
            self._app.processEvents()

    def _freeze_motion(self) -> None:
        """Stop the app's own timers: every frame is driven explicitly instead."""
        button = self.main._btn_toggle
        for animation in (button._hover_animation, button._status_animation, button._breath):
            animation.stop()
        button._anim.stop()
        self.main._timer.stop()

    def _set_main_state(self, state: str) -> None:
        if self._main_state == state:
            return
        if state == "RESULT":
            self._set_main_state("IDLE")
            self.main.show_result(SimpleNamespace(text=self.copy["typed"]), True)
            self.main._result_timer.stop()
        else:
            self.main.update_state(state, None, None)
        self._freeze_motion()
        self._main_state = state

    # -- main window ---------------------------------------------------------
    def main_idle(self, prompt_down: bool = False) -> Image.Image:
        key = prompt_down
        if key not in self._idle_cache:
            self._set_main_state("IDLE")
            self.main._btn_toggle._accent = 0.0
            self.main._btn_prompt.setDown(prompt_down)
            self.main._btn_toggle.update()
            self._settle()
            self._idle_cache[key] = _qt_grab(self.main)
            self.main._btn_prompt.setDown(False)
        return self._idle_cache[key]

    def main_recording(self, elapsed_ms: float) -> Image.Image:
        if elapsed_ms < 0 and self._last_recording is not None:
            return self._last_recording
        self._set_main_state("RECORDING")
        button = self.main._btn_toggle
        sample = speech_level(max(0.0, elapsed_ms))
        button.level_source = lambda: sample
        button._tick()  # the app's own 40 ms animation step
        button._accent = 1 - ease_out(min(1.0, max(0.0, elapsed_ms) / 240))
        self.main._timer_label.setText(f"00:{int(max(0.0, elapsed_ms) // 1000):02d}")
        button.update()
        self._settle(3)
        self._last_recording = _qt_grab(self.main)
        return self._last_recording

    def main_transcribing(self, elapsed_ms: float) -> Image.Image:
        if elapsed_ms < 0 and self._last_transcribing is not None:
            return self._last_transcribing
        self._set_main_state("TRANSCRIBING")
        button = self.main._btn_toggle
        button._tick()
        button._accent = 1 - ease_out(min(1.0, max(0.0, elapsed_ms) / 150))
        button.update()
        self._settle(3)
        self._last_transcribing = _qt_grab(self.main)
        return self._last_transcribing

    def main_result(self) -> Image.Image:
        if self._result is None:
            self._set_main_state("RESULT")
            self._settle()
            self._result = _qt_grab(self.main)
        return self._result

    # -- prompt window -------------------------------------------------------
    def _prompt_grab(self, key: str) -> Image.Image:
        if key not in self._prompt_cache:
            self._settle()
            self._prompt_cache[key] = _qt_grab(self.prompt)
        return self._prompt_cache[key]

    def prompt_ready(self, generate_down: bool = False) -> Image.Image:
        key = "ready-down" if generate_down else "ready"
        if key not in self._prompt_cache:
            assert self._prompt_stage == "ready", "prompt states must be requested in order"
            self.prompt.generate.setDown(generate_down)
            self._prompt_grab(key)
            self.prompt.generate.setDown(False)
        return self._prompt_cache[key]

    def prompt_busy(self, fraction: float) -> Image.Image:
        if fraction < 0 and self._last_busy is not None:
            return self._last_busy
        if self._prompt_stage == "ready":
            self.prompt._generate()
            self.prompt.progress.setRange(0, 1000)
            self._prompt_stage = "busy"
        self.prompt.progress.setValue(round(1000 * max(0.0, fraction)))
        self._settle(3)
        # Busy frames are only shown unzoomed: keep them at display size.
        image = _qt_grab(self.prompt)
        self._last_busy = image.resize((round(image.width * PROMPT_HEIGHT / image.height), PROMPT_HEIGHT),
                                       Image.Resampling.LANCZOS)
        return self._last_busy

    def prompt_result(self, copy_down: bool = False) -> Image.Image:
        if self._prompt_stage == "busy":
            from PyQt6.QtGui import QTextCursor

            self._service.release.set()
            for _ in range(1000):
                self._settle(2)
                if self.prompt._pending is None:
                    break
                time.sleep(0.01)
            self.prompt.output.moveCursor(QTextCursor.MoveOperation.Start)
            self.prompt.output.clearFocus()
            self._prompt_stage = "result"
        key = "result-down" if copy_down else "result"
        if key not in self._prompt_cache:
            self.prompt.copy.setDown(copy_down)
            self._prompt_grab(key)
            self.prompt.copy.setDown(False)
        return self._prompt_cache[key]

    def prompt_copied(self) -> Image.Image:
        if "copied" not in self._prompt_cache:
            self.prompt_result()
            self.prompt._copy()
            self._prompt_stage = "copied"
            self._prompt_grab("copied")
        return self._prompt_cache["copied"]

    def close(self) -> None:
        self._service.release.set()
        self.main.close()
        self.prompt.close()


# --------------------------------------------------------------------------- #
# Environment and entry point
# --------------------------------------------------------------------------- #
def _isolate_environment() -> tempfile.TemporaryDirectory:
    """Point HOME and XDG dirs to a temp tree and drop credential-like variables."""
    for name in list(os.environ):
        if any(word in name.upper() for word in ("KEY", "TOKEN", "SECRET", "PASSWORD")):
            del os.environ[name]
    tmp = tempfile.TemporaryDirectory(prefix="blitztext-demo-home-")
    home = Path(tmp.name)
    os.environ["HOME"] = str(home)
    os.environ["XDG_CONFIG_HOME"] = str(home / ".config")
    os.environ["XDG_DATA_HOME"] = str(home / ".local" / "share")
    os.environ["XDG_CACHE_HOME"] = str(home / ".cache")
    return tmp


def _configure_offscreen_screen(tmp: tempfile.TemporaryDirectory, dpr: float) -> None:
    """Large offscreen screen plus a global scale factor, so windows render at ``dpr``."""
    config = Path(tmp.name) / "offscreen.json"
    config.write_text(
        json.dumps({"screens": [{"name": "demo", "x": 0, "y": 0, "width": round(1600 * dpr),
                                 "height": round(1400 * dpr), "logicalDpi": 96, "logicalBaseDpi": 96, "dpr": 1}]}),
        encoding="utf-8",
    )
    os.environ["QT_QPA_PLATFORM"] = f"offscreen:configfile={config}"
    os.environ["QT_SCALE_FACTOR"] = f"{dpr:g}"


def _checked_output_dir(argument: str | None, default: Path) -> Path:
    """Resolve an output folder; it must lie inside the checkout or the temp dir."""
    if argument is None:
        return default.resolve()
    if any(ord(char) < 32 or ord(char) == 127 for char in argument):
        raise SystemExit("output folder contains control characters")
    resolved = Path(os.path.realpath(os.path.abspath(argument)))
    allowed = (Path.cwd().resolve(), Path(tempfile.gettempdir()).resolve())
    if not any(resolved.is_relative_to(root) for root in allowed):
        raise SystemExit(f"output folder must be inside {allowed[0]} or {allowed[1]}")
    return resolved


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Render the Blitztext Linux README demo.")
    parser.add_argument("gif_dir", nargs="?", help=f"GIF folder (default: {SCREENSHOT_DIR})")
    parser.add_argument("--web-dir", help=f"website folder for GIF copy, MP4 and WebM (default: {WEB_DIR})")
    parser.add_argument("--lang", choices=sorted(LANG_COPY), action="append", help="only these languages")
    args = parser.parse_args(argv)
    gif_dir = _checked_output_dir(args.gif_dir, SCREENSHOT_DIR)
    web_dir = _checked_output_dir(args.web_dir, WEB_DIR)
    gif_dir.mkdir(parents=True, exist_ok=True)
    web_dir.mkdir(parents=True, exist_ok=True)

    isolation = _isolate_environment()
    _configure_offscreen_screen(isolation, GRAB_DPR)
    from PyQt6.QtWidgets import QApplication

    qt_app = QApplication(sys.argv[:1])  # noqa: F841 — keeps the QApplication alive
    for lang in args.lang or ("en", "de"):
        stem = LANG_COPY[lang]["stem"]
        started = time.monotonic()
        grabs = QtGrabs(lang)
        with tempfile.TemporaryDirectory(prefix="blitztext-demo-out-") as tmp:
            outputs = encode(iter_frames(lang, grabs), Path(tmp) / stem)
            grabs.close()
            shutil.copyfile(outputs["gif"], gif_dir / f"{stem}.gif")
            if web_dir != gif_dir:
                shutil.copyfile(outputs["gif"], web_dir / f"{stem}.gif")
            for kind in ("mp4", "webm"):
                shutil.copyfile(outputs[kind], web_dir / f"{stem}.{kind}")
        sizes = ", ".join(f"{kind} {(web_dir / f'{stem}.{kind}').stat().st_size / 1024:.0f} KiB"
                          for kind in ("gif", "mp4", "webm"))
        print(f"  ✓ {stem}: {frame_count()} frames, {total_ms() / 1000:.1f} s, {sizes}"
              f" ({time.monotonic() - started:.0f} s)")
    print("Done.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

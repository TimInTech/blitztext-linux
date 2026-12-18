"""Qt-free tests for the read-aloud audio cache (keys, segmentation, coalescing)."""
from __future__ import annotations

import os
import threading
import time
import wave
from pathlib import Path

import pytest

from app import tts_cache
from app.tts_cache import (
    SynthesisCancelled,
    TtsAudioCache,
    TtsCacheError,
    TtsParams,
    concat_wavs,
    normalize_text,
    piper_engine_id,
    rewrite_wav,
    segment_key,
    split_segments,
    trim_wav,
    wav_duration_ms,
)

PARAMS = TtsParams(provider="piper", voice="/voices/de.onnx", speed=1.0, engine="piper|1:2")


def make_wav(path: Path | str, ms: int, rate: int = 16000) -> str:
    with wave.open(str(path), "wb") as writer:
        writer.setnchannels(1)
        writer.setsampwidth(2)
        writer.setframerate(rate)
        writer.writeframes(b"\x01\x00" * int(rate * ms / 1000))
    return str(path)


def writer_for(ms: int = 200):
    calls: list[str] = []
    lock = threading.Lock()

    def create(output: str) -> None:
        with lock:
            calls.append(output)
        make_wav(output, ms)

    return create, calls


# --------------------------------------------------------------- segmentation

class TestSegmentation:
    def test_normalize_collapses_whitespace(self):
        assert normalize_text("  Hallo \n\t Welt  ") == "Hallo Welt"

    def test_blank_lines_and_sentence_line_ends_split_paragraphs(self):
        text = "Erster Absatz.\nZweiter Absatz!\n\nDritter\numbrochener Absatz"
        segments = split_segments(text)
        assert [s.text for s in segments] == [
            "Erster Absatz.",
            "Zweiter Absatz!",
            "Dritter umbrochener Absatz",
        ]

    def test_offsets_point_into_source_text(self):
        text = "  Eins.\n\n   Zwei 😀 drei.  \n- Punkt a\n- Punkt b"
        for segment in split_segments(text):
            assert normalize_text(text[segment.start:segment.end]) == segment.text
        assert [s.text for s in split_segments(text)] == ["Eins.", "Zwei 😀 drei.", "- Punkt a", "- Punkt b"]

    def test_long_paragraph_is_split_at_sentences(self):
        sentence = "Das ist ein ziemlich langer Testsatz mit vielen Wörtern. "
        text = sentence * 40
        segments = split_segments(text, max_chars=300)
        assert len(segments) > 1
        assert all(len(s.text) <= 300 for s in segments)
        assert all(s.text.endswith(".") for s in segments)
        assert normalize_text(" ".join(s.text for s in segments)) == normalize_text(text)

    def test_overlong_sentence_is_hard_split(self):
        text = "wort " * 200
        segments = split_segments(text, max_chars=100)
        assert all(len(s.text) <= 100 for s in segments)
        assert normalize_text(" ".join(s.text for s in segments)) == normalize_text(text)

    def test_empty_text_has_no_segments(self):
        assert split_segments(" \n\n \t") == []


# ------------------------------------------------------------------- keys

class TestKeys:
    def test_key_ignores_layout_whitespace(self):
        assert segment_key("Hallo  Welt", PARAMS) == segment_key(" Hallo\nWelt ", PARAMS)

    @pytest.mark.parametrize("field,value", [
        ("provider", "openai"),
        ("voice", "/voices/en.onnx"),
        ("speed", 1.25),
        ("model", "gpt-4o-mini-tts"),
        ("engine", "piper|9:9"),
    ])
    def test_every_parameter_changes_the_key(self, field, value):
        changed = TtsParams(**{**PARAMS.__dict__, field: value})
        assert segment_key("Hallo", changed) != segment_key("Hallo", PARAMS)

    def test_text_change_changes_the_key(self):
        assert segment_key("Hallo", PARAMS) != segment_key("Hallo!", PARAMS)

    def test_piper_engine_id_tracks_model_file(self, tmp_path):
        model = tmp_path / "voice.onnx"
        model.write_bytes(b"a")
        first = piper_engine_id(str(model))
        model.write_bytes(b"ab")
        assert piper_engine_id(str(model)) != first


# --------------------------------------------------------------- the cache

class TestCache:
    def test_miss_then_hit_synthesizes_once(self, tmp_path):
        cache = TtsAudioCache(tmp_path / "cache")
        create, calls = writer_for()
        key = segment_key("Hallo", PARAMS)

        first, first_hit = cache.get_or_create(key, create)
        second, second_hit = cache.get_or_create(key, create)

        assert len(calls) == 1
        assert (first_hit, second_hit) == (False, True)
        assert first == second and first.is_file()
        assert cache.stats.created == 1 and cache.stats.hits == 1 and cache.stats.misses == 1

    def test_files_are_private(self, tmp_path):
        cache = TtsAudioCache(tmp_path / "cache")
        create, _ = writer_for()
        path, _ = cache.get_or_create(segment_key("Hallo", PARAMS), create)
        assert (cache.root.stat().st_mode & 0o777) == 0o700
        assert (path.stat().st_mode & 0o777) == 0o600
        # No synthesis work files are left behind.
        assert sorted(p.name for p in cache.root.iterdir()) == [path.name]

    def test_concurrent_requests_share_one_synthesis(self, tmp_path):
        cache = TtsAudioCache(tmp_path / "cache")
        calls = []
        started = threading.Event()

        def slow_create(output: str) -> None:
            calls.append(output)
            started.set()
            time.sleep(0.3)
            make_wav(output, 100)

        key = segment_key("Parallel", PARAMS)
        results = []

        def request():
            results.append(cache.get_or_create(key, slow_create))

        first = threading.Thread(target=request)
        first.start()
        started.wait(2)
        second = threading.Thread(target=request)
        second.start()
        first.join(5)
        second.join(5)

        assert len(calls) == 1
        assert sorted(hit for _path, hit in results) == [False, True]
        assert cache.stats.joined == 1

    def test_waiting_request_can_be_cancelled(self, tmp_path):
        cache = TtsAudioCache(tmp_path / "cache")
        release = threading.Event()
        started = threading.Event()

        def blocking_create(output: str) -> None:
            started.set()
            release.wait(5)
            make_wav(output, 50)

        key = segment_key("Warten", PARAMS)
        owner = threading.Thread(target=lambda: cache.get_or_create(key, blocking_create))
        owner.start()
        started.wait(2)
        with pytest.raises(SynthesisCancelled):
            cache.get_or_create(key, blocking_create, cancelled=lambda: True)
        release.set()
        owner.join(5)
        assert cache.contains(key)

    def test_failed_synthesis_stores_nothing_and_can_be_retried(self, tmp_path):
        cache = TtsAudioCache(tmp_path / "cache")
        key = segment_key("Fehler", PARAMS)

        def failing(_output: str) -> None:
            raise RuntimeError("piper crashed")

        with pytest.raises(RuntimeError, match="piper crashed"):
            cache.get_or_create(key, failing)
        assert not cache.contains(key)

        create, calls = writer_for()
        _path, hit = cache.get_or_create(key, create)
        assert hit is False and len(calls) == 1

    def test_missing_or_invalid_output_is_an_error(self, tmp_path):
        cache = TtsAudioCache(tmp_path / "cache")
        with pytest.raises(TtsCacheError):
            cache.get_or_create(segment_key("a", PARAMS), lambda output: None)
        with pytest.raises(TtsCacheError):
            cache.get_or_create(segment_key("b", PARAMS), lambda output: Path(output).write_bytes(b"no wav"))

    def test_prune_removes_least_recently_used_first(self, tmp_path):
        cache = TtsAudioCache(tmp_path / "cache", max_bytes=10**9)
        keys = [segment_key(f"Text {i}", PARAMS) for i in range(3)]
        for offset, key in enumerate(keys):
            cache.put(key, make_wav(tmp_path / f"src{offset}.wav", 1000))
            os.utime(cache.path_for(key), ns=(offset * 10**9, offset * 10**9))
        cache.get(keys[0])  # touch: becomes most recently used
        cache.max_bytes = cache.path_for(keys[0]).stat().st_size * 2
        cache.prune()
        assert cache.contains(keys[0])
        assert not cache.contains(keys[1])
        assert cache.contains(keys[2])

    def test_pinned_keys_survive_pruning_until_unpinned(self, tmp_path):
        cache = TtsAudioCache(tmp_path / "cache", max_bytes=10**9)
        keys = [segment_key(f"Absatz {i}", PARAMS) for i in range(3)]
        cache.pin(keys)
        cache.pin(keys[:1])  # a second window shows the first paragraph too
        for offset, key in enumerate(keys):
            cache.put(key, make_wav(tmp_path / f"src{offset}.wav", 1000))
        cache.max_bytes = 1
        cache.prune()
        assert all(cache.contains(key) for key in keys)

        cache.unpin(keys)
        cache.prune()
        assert cache.contains(keys[0])  # still pinned once
        assert not cache.contains(keys[1]) and not cache.contains(keys[2])
        cache.unpin(keys[:1])
        cache.prune()
        assert not cache.contains(keys[0])

    def test_default_limit_is_256_mib_for_the_shared_cache(self, tmp_path, monkeypatch):
        assert tts_cache.DEFAULT_MAX_BYTES == 256 * 1024 * 1024
        assert TtsAudioCache(tmp_path / "cache").max_bytes == 256 * 1024 * 1024
        monkeypatch.setattr(tts_cache, "_shared_cache", None)
        monkeypatch.setattr(tts_cache, "default_cache_root", lambda: tmp_path / "shared")
        shared = tts_cache.shared_cache()
        assert shared.max_bytes == 256 * 1024 * 1024
        assert tts_cache.shared_cache() is shared

    def test_put_evicts_least_recently_used_without_explicit_prune(self, tmp_path):
        probe = TtsAudioCache(tmp_path / "probe")
        probe.put(segment_key("x", PARAMS), make_wav(tmp_path / "p.wav", 1000))
        one = probe.size_bytes()
        cache = TtsAudioCache(tmp_path / "cache", max_bytes=one * 2 + one // 2)
        keys = [segment_key(f"Text {i}", PARAMS) for i in range(4)]
        for offset, key in enumerate(keys):
            cache.put(key, make_wav(tmp_path / f"s{offset}.wav", 1000))
            os.utime(cache.path_for(key), ns=((offset + 1) * 10**9,) * 2)
        assert cache.size_bytes() <= cache.max_bytes
        assert cache.contains(keys[3])
        assert not cache.contains(keys[0])

    def test_entry_just_stored_survives_even_above_the_limit(self, tmp_path):
        cache = TtsAudioCache(tmp_path / "cache", max_bytes=1)
        key = segment_key("Gross", PARAMS)
        cache.put(key, make_wav(tmp_path / "a.wav", 500))
        assert cache.contains(key)
        other = segment_key("Naechster", PARAMS)
        cache.put(other, make_wav(tmp_path / "b.wav", 500))
        assert cache.contains(other) and not cache.contains(key)

    def test_unpin_never_goes_below_zero(self, tmp_path):
        cache = TtsAudioCache(tmp_path / "cache", max_bytes=1)
        key = segment_key("Absatz", PARAMS)
        cache.unpin([key])  # closing a window that never pinned anything
        cache.pin([key])
        cache.unpin([key])
        cache.unpin([key])
        cache.pin([key])
        cache.put(key, make_wav(tmp_path / "a.wav", 500))
        cache.unpin([key])
        cache.prune()
        assert not cache.contains(key)

    def test_clear_empties_the_cache_and_it_stays_usable(self, tmp_path):
        cache = TtsAudioCache(tmp_path / "cache")
        create, calls = writer_for()
        key = segment_key("Absatz", PARAMS)
        cache.get_or_create(key, create)
        cache.clear()
        assert cache.size_bytes() == 0 and not cache.contains(key)
        _, from_cache = cache.get_or_create(key, create)
        assert not from_cache and len(calls) == 2

    def test_rejects_keys_that_are_not_hashes(self, tmp_path):
        cache = TtsAudioCache(tmp_path / "cache")
        with pytest.raises(ValueError):
            cache.path_for("../etc/passwd")

    def test_default_root_uses_private_user_runtime_dir(self, tmp_path, monkeypatch):
        user_dir = tmp_path / str(os.getuid())
        user_dir.mkdir(mode=0o700)
        monkeypatch.setattr(tts_cache, "USER_RUNTIME_BASE", tmp_path)
        assert tts_cache.default_cache_root() == user_dir / "blitztext-linux" / "tts-cache"

    def test_runtime_dir_ignores_shared_directory(self, tmp_path, monkeypatch):
        user_dir = tmp_path / "run" / str(os.getuid())
        user_dir.mkdir(parents=True)
        user_dir.chmod(0o755)  # readable by others: not private
        monkeypatch.setattr(tts_cache, "USER_RUNTIME_BASE", tmp_path / "run")
        monkeypatch.setattr(tts_cache.tempfile, "tempdir", str(tmp_path))
        result = Path(tts_cache.runtime_dir())
        assert result == tmp_path / f"blitztext-linux-{os.getuid()}"
        assert (result.stat().st_mode & 0o777) == 0o700

    def test_runtime_dir_does_not_reuse_foreign_or_open_folder(self, tmp_path, monkeypatch):
        monkeypatch.setattr(tts_cache, "USER_RUNTIME_BASE", tmp_path / "missing")
        monkeypatch.setattr(tts_cache.tempfile, "tempdir", str(tmp_path))
        shared = tmp_path / f"blitztext-linux-{os.getuid()}"
        shared.mkdir()
        shared.chmod(0o777)
        result = Path(tts_cache.runtime_dir())
        assert result != shared
        assert (result.stat().st_mode & 0o777) == 0o700


# ------------------------------------------------------------- wav helpers

class TestWavHelpers:
    def test_duration_concat_and_trim(self, tmp_path):
        a = make_wav(tmp_path / "a.wav", 400)
        b = make_wav(tmp_path / "b.wav", 600)
        joined = tmp_path / "joined.wav"
        concat_wavs([a, b], joined)
        assert wav_duration_ms(joined) == 1000

        trimmed = tmp_path / "trimmed.wav"
        trim_wav(joined, 250, trimmed)
        assert wav_duration_ms(trimmed) == 750

    def test_concat_rejects_mixed_formats(self, tmp_path):
        a = make_wav(tmp_path / "a.wav", 100, rate=16000)
        b = make_wav(tmp_path / "b.wav", 100, rate=22050)
        with pytest.raises(ValueError):
            concat_wavs([a, b], tmp_path / "out.wav")

    def test_rewrite_fixes_streamed_header(self, tmp_path):
        good = make_wav(tmp_path / "good.wav", 500)
        data = bytearray(Path(good).read_bytes())
        # Streamed responses announce an unknown size (0xFFFFFFFF).
        data[4:8] = b"\xff\xff\xff\xff"
        data[40:44] = b"\xff\xff\xff\xff"
        streamed = tmp_path / "streamed.wav"
        streamed.write_bytes(bytes(data))
        fixed = tmp_path / "fixed.wav"
        rewrite_wav(streamed, fixed)
        assert wav_duration_ms(fixed) == 500

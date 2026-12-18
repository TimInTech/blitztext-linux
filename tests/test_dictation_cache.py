import io
import wave
from concurrent.futures import ThreadPoolExecutor

import pytest

from app import dictation_cache as dc
from app.config import BlitztextConfig


@pytest.fixture
def cache(tmp_path, monkeypatch):
    monkeypatch.setattr(dc, "runtime_dir", lambda: str(tmp_path))
    return dc.DictationCache(BlitztextConfig(tmp_path / "cfg"))


def put(cache):
    buf = io.BytesIO()
    with wave.open(buf, "wb") as audio:
        audio.setparams((1, 2, 16000, 0, "NONE", ""))
        audio.writeframes(bytes(32))
    return cache.put(buf.getvalue(), mode="test", language="de", backend="local")


def test_retention(cache, monkeypatch):
    now = [100]
    monkeypatch.setattr(dc.time, "time", lambda: now[0])
    first = put(cache)
    for _ in range(20):
        now[0] += 1
        put(cache)
    assert len(cache.list()) == 20 and cache.get(first) is None
    now[0] += 86401
    cache.prune()
    assert not cache.list()


def test_parallel(cache, tmp_path):
    with ThreadPoolExecutor(5) as pool:
        keys = list(pool.map(put, [cache] * 12))
    assert {m["id"] for m in cache.list()} == set(keys)
    root = tmp_path / "dictation-cache"
    assert root.stat().st_mode & 0o777 == 0o700
    assert all(p.stat().st_mode & 0o777 == 0o600 for p in root.iterdir())
    assert cache.update(keys[0], result="ok")
    assert cache.get(keys[0])[0]["result"] == "ok"
    assert cache.delete(keys[0])
    cache.clear()
    assert not list(root.iterdir())


def test_invalid(cache, tmp_path):
    root = tmp_path / "dictation-cache"
    (root / (put(cache) + ".json")).write_bytes(b"{")
    (root / (put(cache) + ".wav")).write_bytes(b"bad")
    key = put(cache)
    path = root / (key + ".wav")
    path.rename(tmp_path / "outside")
    path.symlink_to(tmp_path / "outside")
    assert not cache.list()
    assert not cache.delete("../outside")
    cache.clear()
    assert path.is_symlink() and path.exists()


def test_disabled(cache, tmp_path):
    cache.config.dictation_cache_enabled = False
    assert put(cache) is None
    assert not (tmp_path / "dictation-cache").exists()

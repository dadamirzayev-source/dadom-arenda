"""Кнопка «Обновить»: программа только оставляет сигнал."""
import json
import os
import time

import aiohttp
import pytest

from app import update
from tests.conftest import AZIZ, OWNER

V = "a" * 40


@pytest.fixture
def control(tmp_path, monkeypatch):
    (tmp_path / "in").mkdir()
    (tmp_path / "out").mkdir()
    (tmp_path / "out/version").write_text(V + "\n")
    monkeypatch.setattr(update, "CONTROL", tmp_path)
    monkeypatch.setattr(update, "_seen", {"at": 0.0, "of": "", "changes": []})
    calls = []

    async def fetch(v):
        calls.append(v)
        return ["Новое"]
    monkeypatch.setattr(update, "fetch", fetch)
    return tmp_path, calls


async def test_look_and_start(api, control):
    folder, calls = control
    d = await api(OWNER, "GET", "/update")
    assert d["changes"] == ["Новое"] and d["state"] == "idle" and d["version"] == V[:7]
    await api(OWNER, "GET", "/update")
    assert len(calls) == 1  # GitHub не спрашиваем при каждом открытии
    await api(AZIZ, "POST", "/update", 403)
    await api(OWNER, "POST", "/update")
    assert (folder / "in/request").read_bytes() == b""
    assert (await api(OWNER, "GET", "/update"))["state"] == "waiting"
    os.utime(folder / "in/request", (1, 1))  # служба не откликнулась
    assert (await api(OWNER, "GET", "/update"))["why"] == "service"


async def test_progress(api, control, monkeypatch):
    folder, _ = control

    def status(**d):
        (folder / "out/status.json").write_text(json.dumps(d))
    status(state="running", why="", at=int(time.time()))
    assert (await api(OWNER, "GET", "/update"))["state"] == "running"
    status(state="running", why="", at=1)
    assert (await api(OWNER, "GET", "/update"))["state"] == "failed"
    status(state="failed", why="git", at=1)
    assert (await api(OWNER, "GET", "/update"))["why"] == "git"

    async def down(v):
        raise aiohttp.ClientError
    monkeypatch.setattr(update, "fetch", down)
    monkeypatch.setattr(update, "_seen", {"at": 0.0, "of": "", "changes": []})
    assert (await api(OWNER, "GET", "/update"))["net"] is False
    (folder / "out/version").unlink()
    assert (await api(OWNER, "GET", "/update"))["ready"] is False
    await api(OWNER, "POST", "/update", 503)

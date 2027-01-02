"""Обновление программы из настроек. Сама программа ничего не ставит: она оставляет сигнал,
а обновление делает служба сервера (update.sh), которая берёт версию только с GitHub."""
import asyncio
import json
import re
import time
from pathlib import Path

import aiohttp
from fastapi import APIRouter, HTTPException

from .api import Boss, S
from .service import log

update_api = APIRouter(prefix="/api/update")
CONTROL = Path("/control")
REPO = "https://api.github.com/repos/dadamirzayev-source/dadom-arenda/compare/{}...main"
APK = Path(__file__).with_name("apk_version.txt")
KEEP, FRESH = 1800, 20  # GitHub без ключа отвечает 60 раз в час
_seen: dict = {"at": 0.0, "of": "", "changes": []}


def current() -> str:
    try:
        v = (CONTROL / "out" / "version").read_text().strip()
    except OSError:
        return ""
    return v if re.fullmatch(r"[0-9a-f]{40}", v) else ""


def progress() -> dict:
    """waiting: сигнал оставлен, running: ставится, failed: не вышло, idle: ничего не происходит."""
    try:
        age = time.time() - (CONTROL / "in" / "request").stat().st_mtime
        return dict(state="waiting" if age < 120 else "failed", why="" if age < 120 else "service")
    except OSError:
        pass
    try:
        d = json.loads((CONTROL / "out" / "status.json").read_text())
    except (OSError, ValueError):
        return dict(state="idle", why="")
    if d["state"] == "running":
        return dict(state="running", why="") if time.time() - d["at"] < 1800 else dict(state="failed", why="install")
    return dict(state="failed", why=d.get("why", "")) if d["state"] == "failed" else dict(state="idle", why="")


async def fetch(version: str) -> list[str]:
    """Что изменилось с этой версии, новое сверху."""
    async with aiohttp.ClientSession(timeout=aiohttp.ClientTimeout(total=12)) as http, http.get(REPO.format(version)) as r:
        r.raise_for_status()
        d = await r.json()
    return [c["commit"]["message"].split("\n")[0][:160] for c in reversed(d.get("commits", []))]


@update_api.get("")
async def look(w: Boss, fresh: bool = False):
    v = current()
    out = dict(version=v[:7], ready=bool(v), apk=int(APK.read_text()), changes=[], net=True, **progress())
    if v and out["state"] not in ("waiting", "running"):
        if _seen["of"] != v or time.monotonic() - _seen["at"] > (FRESH if fresh else KEEP):
            try:
                _seen.update(changes=await fetch(v), of=v, at=time.monotonic())
            except (aiohttp.ClientError, asyncio.TimeoutError, ValueError, KeyError):
                out["net"] = False
        if _seen["of"] == v:
            out["changes"] = _seen["changes"]
    return out


@update_api.post("")
async def start(w: Boss, s: S):
    if not current():
        raise HTTPException(503, "update_off")
    if progress()["state"] in ("waiting", "running"):
        return {"ok": True}
    log(s, w.user.tg_id, "update_started", version=current()[:7])
    await s.commit()
    try:
        (CONTROL / "in" / "request").unlink(missing_ok=True)
        (CONTROL / "in" / "request").touch()
    except OSError:
        raise HTTPException(503, "update_off")
    return {"ok": True}

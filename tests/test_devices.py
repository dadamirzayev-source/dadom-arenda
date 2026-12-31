"""Вход в приложение на телефоне по коду из бота."""
import re

from app import devices
from tests.conftest import ADMIN, AZIZ, OWNER


def code_from(text):
    return re.search(r"<b>(\d{4} \d{4})</b>", text)[1]


async def enter(api, code, name="Samsung"):
    return await api.raw.post("/api/login", json={"code": code, "name": name})


async def me(api, token):
    return (await api.raw.get("/api/home", headers={"Authorization": "app " + token})).status_code


async def test_code_works_once_and_device_can_be_off(tg, api):
    await tg.say(OWNER, text="/app")
    code = code_from(tg.texts(OWNER)[-1])
    r = await enter(api, code)
    token = r.json()["token"]
    assert await me(api, token) == 200
    assert "Samsung" in tg.texts(OWNER)[-1]
    assert (await enter(api, code)).status_code == 403
    [d] = await api(OWNER, "GET", "/devices")
    assert token not in str(d)
    # Чужое устройство не отключить и не увидеть
    assert not await api(ADMIN, "GET", "/devices")
    await tg.press(ADMIN, f"off:{d['id']}")
    assert await me(api, token) == 200
    await tg.press(OWNER, f"off:{d['id']}")
    assert await me(api, token) == 401


async def test_code_expires_and_new_replaces_old(tg, api, clock):
    await tg.press(OWNER, "app")
    old = code_from(tg.texts(OWNER)[-1])
    await tg.press(OWNER, "code")
    new = code_from(tg.texts(OWNER)[-1])
    assert (await enter(api, old)).status_code == 403
    clock.set("2027-01-01 12:11")
    assert (await enter(api, new)).status_code == 403


async def test_only_staff(tg, api, monkeypatch):
    before = len(tg.texts(AZIZ))
    await tg.press(AZIZ, "app")
    await tg.say(AZIZ, text="/app")
    assert len(tg.texts(AZIZ)) == before
    await api(AZIZ, "POST", "/devices/invite", 403)
    await api(ADMIN, "POST", "/devices/invite")
    token = (await enter(api, code_from(tg.texts(ADMIN)[-1]))).json()["token"]
    monkeypatch.setattr(devices.config, "admin_id", None)
    assert await me(api, token) == 401


async def test_idle_and_guessing(tg, api, clock, monkeypatch):
    devices._misses.clear()
    await tg.say(OWNER, text="/app")
    token = (await enter(api, code_from(tg.texts(OWNER)[-1]))).json()["token"]
    clock.set("2027-06-01 12:00")
    assert await me(api, token) == 200
    clock.set("2027-11-01 12:00")
    assert await me(api, token) == 200
    clock.set("2028-06-01 12:00")
    assert await me(api, token) == 401
    monkeypatch.setattr(devices, "MISSES", 3)
    assert [(await enter(api, "0")).status_code for _ in range(4)] == [403, 403, 403, 429]
    devices._misses.clear()

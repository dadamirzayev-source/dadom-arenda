"""Балансы коммуналки: пароль не виден, телефон получает задание по одному, баланс видят все."""
import pytest
from sqlalchemy import select

from app import vault
from app.db import Session
from app.jobs import digest
from app.models import Cabinet
from tests.conftest import AZIZ, OWNER
from tests.test_devices import code_from

KEY = {"login": "14207", "password": "сек рет"}


@pytest.fixture
async def phone(tg, api, clock):
    """Приложение на телефоне: вход по коду, а не через Telegram."""
    await tg.say(OWNER, text="/app")
    token = (await api.raw.post("/api/login", json={"code": code_from(tg.texts(OWNER)[-1])})).json()["token"]

    async def call(path, body=None, code=200):
        r = await api.raw.post("/api/cabinets" + path, json=body or {}, headers={"Authorization": "app " + token})
        assert r.status_code == code, r.text
        return r.json()
    return call


async def flat(api, title="А", **accounts):
    return (await api(OWNER, "POST", "/flats", 201, json={"title": title, "accounts": accounts}))["id"]


async def test_balance_reaches_everyone(api, phone, clock):
    a = await flat(api, electricity="0000001")
    await api(OWNER, "PUT", f"/cabinets/{a}/electricity", json=KEY)
    async with Session() as s:
        assert "сек" not in (await s.scalar(select(Cabinet))).secret
    job = await phone("/next")
    assert job == {"flat_id": a, "kind": "electricity", "account": "0000001", **KEY}
    assert await phone("/next") is None  # второй телефон то же самое не получит
    await phone(f"/{a}/electricity/result", {"amount": -85000})
    f = await api(OWNER, "GET", f"/flats/{a}")
    assert f["balances"]["electricity"] == {"amount": -85000, "at": "2027-01-01T12:00+05:00"}
    assert f["cabinets"]["electricity"]["state"] == "ok" and "рет" not in str(f)
    async with Session() as s:
        assert "А, свет: долг <b>85" in await digest(s, "ru", {})
    clock.set("2027-01-01 15:59")
    assert await phone("/next") is None
    clock.set("2027-01-01 16:01")  # прошло 4 часа
    assert (await phone("/next"))["flat_id"] == a


async def test_wrong_password_is_not_repeated(api, phone, clock):
    a = await flat(api)
    await api(OWNER, "PUT", f"/cabinets/{a}/electricity", json=KEY)
    await phone("/next")
    await phone(f"/{a}/electricity/result", {"error": "login", "info": "Parol noto‘g‘ri"})
    clock.set("2027-01-20 12:00")
    assert await phone("/next") is None and await phone("/next", {"flat_id": a}) is None
    await api(OWNER, "PUT", f"/cabinets/{a}/electricity", json=KEY)
    assert await phone("/next")


async def test_retry_and_button(api, phone, clock):
    a = await flat(api)
    await api(OWNER, "PUT", f"/cabinets/{a}/electricity", json=KEY)
    await phone("/next")
    await phone(f"/{a}/electricity/result", {"error": "timeout"})
    assert await phone("/next", {"flat_id": a}) is None
    clock.set("2027-01-01 12:03")
    assert await phone("/next") is None
    assert await phone("/next", {"flat_id": a})  # кнопка «Обновить»
    clock.set("2027-01-01 13:10")
    assert await phone("/next")


async def test_limits(api, phone, monkeypatch):
    a = await flat(api)
    url = f"/cabinets/{a}/electricity"
    await api(AZIZ, "PUT", url, 403, json=KEY)
    await api(OWNER, "PUT", f"/cabinets/{a}/gas", 422, json=KEY)
    await api(OWNER, "PUT", url, json=KEY)
    await api(OWNER, "POST", "/cabinets/next", 403, json={})  # через Telegram пароль не отдаётся
    await phone(f"/{a}/electricity/result", {}, 422)
    await api(OWNER, "DELETE", f"/flats/{a}")
    assert await phone("/next") is None
    async with Session() as s:
        assert not (await s.scalars(select(Cabinet))).all()
    monkeypatch.setattr(vault.config, "vault_key", "")
    b = await flat(api, "Б")
    await api(OWNER, "PUT", f"/cabinets/{b}/electricity", 503, json=KEY)

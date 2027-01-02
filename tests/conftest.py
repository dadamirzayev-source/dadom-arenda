"""Тесты идут на настоящем PostgreSQL: TEST_DATABASE_URL должен указывать на пустую базу."""
import hashlib
import hmac
import json
import os
import tempfile
import time
from datetime import datetime
from urllib.parse import urlencode

os.environ.update(BOT_TOKEN="123456:TEST", OWNER_ID="1001", ADMIN_ID="1002", APP_URL="https://example.test",
                  DATA_DIR=tempfile.mkdtemp(), VAULT_KEY="MDEyMzQ1Njc4OTAxMjM0NTY3ODkwMTIzNDU2Nzg5MDE=",
                  DATABASE_URL=os.environ.get("TEST_DATABASE_URL", "postgresql+asyncpg://postgres@127.0.0.1:5544/arenda_test"))

import httpx
import pytest
from aiogram import Bot
from aiogram.client.default import DefaultBotProperties
from aiogram.client.session.base import BaseSession
from aiogram.methods import AnswerCallbackQuery, SendMessage
from aiogram.types import CallbackQuery, Chat, Message, Update, User

from app import bot as botmod
from app import assistant, jobs, money, notify, service
from app.config import config
from app.db import engine
from app.main import app
from app.models import Base

OWNER, ADMIN, AZIZ, STRANGER = 1001, 1002, 2001, 2002


def sign(tg_id, token="123456:TEST", at=None):
    data = {"user": json.dumps({"id": tg_id, "first_name": f"U{tg_id}"}), "auth_date": str(int(at or time.time()))}
    check = "\n".join(f"{k}={v}" for k, v in sorted(data.items()))
    key = hmac.new(b"WebAppData", token.encode(), hashlib.sha256).digest()
    return urlencode(data | {"hash": hmac.new(key, check.encode(), hashlib.sha256).hexdigest()})


@pytest.fixture(autouse=True)
async def clean():
    async with engine.begin() as c:
        await c.run_sync(Base.metadata.drop_all)
        await c.run_sync(Base.metadata.create_all)


@pytest.fixture
def clock(monkeypatch):
    class Clock:
        def set(self, text):
            self.at = datetime.fromisoformat(text).replace(tzinfo=config.tz)
    c = Clock()
    c.set("2027-01-01 12:00")
    monkeypatch.setattr(service, "now", lambda: c.at)
    for module in (botmod, jobs, money, assistant):
        monkeypatch.setattr(module, "now", lambda: c.at)
    return c


@pytest.fixture
def sent(monkeypatch):
    box = []

    async def fake(tg_id, text, markup=None):
        box.append((tg_id, text, markup))
        return True
    monkeypatch.setattr(notify, "send", fake)
    return box


@pytest.fixture
async def api(clock, sent):
    async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://t") as c:
        async def call(who, method, path, status=200, **kw):
            r = await c.request(method, "/api" + path, headers={"Authorization": "tma " + sign(who)}, **kw)
            assert r.status_code == status, f"{method} {path}: {r.status_code} {r.text}"
            return r.json() if "json" in r.headers.get("content-type", "") else r.content
        call.raw = c
        yield call


@pytest.fixture
def make(api):
    async def lease(flat="Чиланзар", **kw):
        f = await api(OWNER, "POST", "/flats", 201, json={"title": flat, "cadastre": "10:05", "accounts": {"gas": "555"}})
        body = dict(tenant_name="Азиз", tenant_phone="90 555 01 42", start="2027-01-05", end="2028-01-04", pay_day=5,
                    price=4_500_000, deposit=4_500_000) | kw
        return await api(OWNER, "POST", f"/flats/{f['id']}/lease", 201, json=body)
    return lease


@pytest.fixture
def join():
    """Человек подтвердил номер в боте."""
    async def go(tg_id, phone="998905550142"):
        from app import actions
        from app.db import Session
        async with Session() as s:
            u = await service.get_user(s, tg_id, "T")
            u.phone = phone
            await s.commit()
            return await actions.try_link(s, u)
    return go


class Fake(BaseSession):
    def __init__(self):
        super().__init__()
        self.out = []

    async def close(self): ...

    async def stream_content(self, *a, **k):
        yield b""

    async def make_request(self, bot, method, timeout=None):
        self.out.append(method)
        if isinstance(method, SendMessage):
            return Message(message_id=len(self.out), date=datetime.now(), chat=Chat(id=method.chat_id, type="private"), text=method.text)
        return True


@pytest.fixture(scope="session")
def dp():
    return botmod.dispatcher()


@pytest.fixture
def tg(dp, api, monkeypatch):
    session = Fake()
    bot = Bot("123456:TEST", session=session, default=DefaultBotProperties(parse_mode="HTML"))
    monkeypatch.setattr(notify, "bot", bot)

    async def real(tg_id, text, markup=None):
        await bot.send_message(tg_id, text, reply_markup=markup)
        return True
    monkeypatch.setattr(notify, "send", real)

    def base(i):
        return dict(message_id=1, date=datetime.now(), chat=Chat(id=i, type="private"),
                    from_user=User(id=i, is_bot=False, first_name="Т"))

    class Tg:
        def texts(self, to): return [m.text for m in session.out if isinstance(m, SendMessage) and m.chat_id == to]
        def last(self, to): return [m for m in session.out if isinstance(m, SendMessage) and m.chat_id == to][-1]

        async def say(self, i, **kw):
            await dp.feed_update(bot, Update(update_id=1, message=Message(**base(i), **kw)))

        async def press(self, i, data):
            await dp.feed_update(bot, Update(update_id=1, callback_query=CallbackQuery(
                id="1", from_user=User(id=i, is_bot=False, first_name="Т"), chat_instance="1", data=data,
                message=Message(**base(i), text="x"))))
            assert any(isinstance(m, AnswerCallbackQuery) for m in session.out)
    return Tg()

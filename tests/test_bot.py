"""Проверяет сами кнопки бота: события подаются так же, как их присылает Telegram."""
from datetime import datetime

import pytest
from aiogram import Bot
from aiogram.client.default import DefaultBotProperties
from aiogram.client.session.base import BaseSession
from aiogram.methods import AnswerCallbackQuery, SendMessage
from aiogram.types import CallbackQuery, Chat, Contact, Message, Update, User

from app import bot as botmod
from app import notify
from tests.conftest import AZIZ, OWNER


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


def share(i, phone="+998905550142"):
    return Contact(phone_number=phone, first_name="А", user_id=i)


async def test_whole_path_in_bot(tg, api, make, clock):
    x = await make()
    await tg.say(AZIZ, text="/start")
    assert "Tilni tanlang" in tg.texts(AZIZ)[-1]
    await tg.press(AZIZ, "lang:uz")
    assert "telefon" in tg.texts(AZIZ)[-1]
    await tg.say(AZIZ, contact=share(OWNER))  # чужой контакт
    assert "Aynan" in tg.texts(AZIZ)[-1]
    assert not (await api(AZIZ, "GET", "/tenant"))["leases"]
    await tg.say(AZIZ, contact=share(AZIZ))
    assert "ulandi" in tg.texts(AZIZ)[-1] and "подключился" in tg.texts(OWNER)[-1]

    clock.set("2027-01-05 12:00")
    await tg.press(AZIZ, f"claim:{x['id']}")
    ask = tg.last(OWNER)
    ok = ask.reply_markup.inline_keyboard[0][0].callback_data
    await tg.press(AZIZ, ok)  # арендатор не может подтвердить сам себе
    assert (await api(OWNER, "GET", "/home"))["debt"]["UZS"] == 4_500_000
    await tg.press(OWNER, ok)
    assert (await api(OWNER, "GET", "/home"))["debt"]["UZS"] == 0
    assert "qabul qilindi" in tg.texts(AZIZ)[-1]
    await tg.press(OWNER, ok)
    assert "уже обработана" in tg.texts(OWNER)[-1]
    await tg.press(AZIZ, f"renew:{x['id']}")
    assert any("продлить" in m for m in tg.texts(OWNER))


async def test_unknown_phone_and_owner_start(tg, api):
    await tg.say(AZIZ, text="/start")
    await tg.press(AZIZ, "lang:ru")
    await tg.say(AZIZ, contact=share(AZIZ))
    assert "не привязан" in tg.texts(AZIZ)[-1]
    await tg.say(OWNER, text="/start")
    assert "ваши квартиры" in tg.texts(OWNER)[-1]
    await tg.say(STR := 3001, text="/id")
    assert str(STR) in tg.texts(STR)[-1]

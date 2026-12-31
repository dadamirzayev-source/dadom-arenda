"""Проверяет сами кнопки бота: события подаются так же, как их присылает Telegram."""
from aiogram.types import Contact

from tests.conftest import AZIZ, OWNER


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

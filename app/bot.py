from datetime import timedelta

from aiogram import Dispatcher, F, Router
from aiogram.filters import Command, CommandStart
from aiogram.types import (CallbackQuery, ErrorEvent, KeyboardButton, Message, ReplyKeyboardMarkup,
                           ReplyKeyboardRemove)
from sqlalchemy import select

from . import actions, notify
from .config import config
from .db import Session
from .logic import normalize_phone
from .models import Lease, Reminder, User
from .notify import B, app_button, kb
from .service import get_user, now, one_lease, owner_lang, today
from .texts import day, money, t

router = Router()
router.message.filter(F.chat.type == "private")

LANGS = [B(text="O‘zbekcha", callback_data="lang:uz"), B(text="Русский", callback_data="lang:ru")]


async def person(s, m: Message | CallbackQuery) -> User:
    u = await get_user(s, m.from_user.id, m.from_user.full_name, m.from_user.language_code)
    await s.commit()
    return u


async def welcome(m: Message, user: User, s) -> None:
    lang = user.lang
    if user.tg_id in config.staff:
        await m.answer(t(lang, "hello_owner"), reply_markup=kb([app_button(lang)], LANGS))
        return
    has = await one_lease(s, Lease.tenant_id == user.id, Lease.status == "active")
    if has:
        await m.answer(t(lang, "hello_tenant"), reply_markup=kb([app_button(lang)], LANGS))
    elif user.phone:
        if not await actions.try_link(s, user):
            await m.answer(t(lang, "not_found", phone=user.phone), reply_markup=kb(LANGS))
    else:
        await m.answer(t(lang, "share"), reply_markup=ReplyKeyboardMarkup(
            keyboard=[[KeyboardButton(text=t(lang, "share_btn"), request_contact=True)]], resize_keyboard=True))


@router.message(CommandStart())
async def start(m: Message):
    async with Session() as s:
        new = not await s.scalar(select(User.id).where(User.tg_id == m.from_user.id))
        user = await person(s, m)
        if new and user.tg_id not in config.staff:
            await m.answer("Tilni tanlang / Выберите язык", reply_markup=kb(LANGS))
            return
        await welcome(m, user, s)


@router.message(Command("id"))
async def my_id(m: Message):
    await m.answer(f"Telegram ID: <code>{m.from_user.id}</code>")


@router.callback_query(F.data.startswith("lang:"))
async def set_lang(c: CallbackQuery):
    async with Session() as s:
        user = await person(s, c)
        user.lang = "uz" if c.data == "lang:uz" else "ru"
        await s.commit()
        await c.answer(t(user.lang, "lang_ok"))
        if isinstance(c.message, Message):
            await c.message.edit_reply_markup(reply_markup=None)
            await welcome(c.message, user, s)


@router.message(F.contact)
async def contact(m: Message):
    async with Session() as s:
        user = await person(s, m)
        # Чужой контакт не подойдёт: иначе по номеру можно было бы увидеть чужой договор
        if m.contact.user_id != m.from_user.id:
            await m.answer(t(user.lang, "own_contact"))
            return
        user.phone = normalize_phone(m.contact.phone_number)
        await s.commit()
        await m.answer("+" + user.phone, reply_markup=ReplyKeyboardRemove())
        if not await actions.try_link(s, user):
            if user.tg_id in config.staff or await one_lease(s, Lease.tenant_id == user.id, Lease.status == "active"):
                await welcome(m, user, s)
            else:
                await m.answer(t(user.lang, "not_found", phone=user.phone))


@router.callback_query(F.data.regexp(r"^(ok|no):\d+$"))
async def decide(c: CallbackQuery):
    if c.from_user.id not in config.staff:
        return await c.answer()
    kind, pid = c.data.split(":")
    async with Session() as s:
        user = await person(s, c)
        lang = user.lang
        try:
            p = await actions.settle(s, int(pid), c.from_user.id, ok=kind == "ok")
        except actions.Refuse as e:
            text = t(lang, str(e))
        else:
            lease = await one_lease(s, Lease.id == p.lease_id)
            text = t(lang, "claim_done", sum=money(p.amount, lease.currency, lang)) if kind == "ok" else t(lang, "claim_refused")
        await c.answer()
        if isinstance(c.message, Message):
            await c.message.edit_reply_markup(reply_markup=None)
            await c.message.reply(text)


@router.callback_query(F.data.regexp(r"^r_(done|hour|day):\d+$"))
async def reminder(c: CallbackQuery):
    if c.from_user.id not in config.staff:
        return await c.answer()
    what, rid = c.data.split(":")
    async with Session() as s:
        lang = (await person(s, c)).lang
        r = await s.get(Reminder, int(rid), with_for_update=True)
        if not r or r.status != "active":
            text = t(lang, "r_old")
        elif what == "r_done":
            if r.repeat == "none":
                r.status = "done"
            text = t(lang, "r_ok")
        else:
            at = now().replace(second=0, microsecond=0) + (timedelta(hours=1) if what == "r_hour" else timedelta(days=1))
            if r.repeat == "none":
                r.at, r.day, r.sent = at, at.day, False
            else:  # расписание не сдвигаем, добавляем разовое
                s.add(Reminder(text=r.text, at=at, day=at.day, repeat="none", flat_id=r.flat_id))
            text = t(lang, "r_later", when=f"{day(at.date(), lang, today())}, {at:%H:%M}")
        await s.commit()
        await c.answer()
        if isinstance(c.message, Message):
            await c.message.edit_reply_markup(reply_markup=None)
            await c.message.reply(text)


@router.callback_query(F.data.regexp(r"^(claim|renew):\d+$"))
async def from_tenant(c: CallbackQuery):
    kind, lid = c.data.split(":")
    async with Session() as s:
        user = await person(s, c)
        lease = await one_lease(s, Lease.id == int(lid), Lease.tenant_id == user.id, Lease.status == "active")
        if not lease:
            return await c.answer()
        if kind == "claim":
            try:
                await actions.claim(s, lease)
                text = t(user.lang, "claim_sent")
            except actions.Refuse as e:
                text = t(user.lang, str(e))
        else:
            lang = await owner_lang(s)
            await notify.send(config.owner_id, t(lang, "renew_owner", name=lease.tenant_name, flat=lease.flat.title,
                                                 date=day(lease.end, lang) if lease.end else t(lang, "open_ended")),
                              kb([app_button(lang, f"?open=flat/{lease.flat_id}")]))
            text = t(user.lang, "renew_sent")
        await c.answer()
        if isinstance(c.message, Message):
            await c.message.edit_reply_markup(reply_markup=None)
            await c.message.reply(text)


@router.message()
async def other(m: Message):
    async with Session() as s:
        user = await person(s, m)
        if m.voice and user.tg_id in config.staff:
            await m.answer(t(user.lang, "voice"), reply_markup=kb([app_button(user.lang)]))
        elif user.phone or user.tg_id in config.staff:
            await m.answer(t(user.lang, "unknown"), reply_markup=kb([app_button(user.lang)]))
        else:
            await welcome(m, user, s)


@router.error()
async def failed(e: ErrorEvent):
    notify.log.exception("Ошибка бота", exc_info=e.exception)
    await notify.alert(f"бот: {type(e.exception).__name__}: {e.exception}")


def dispatcher() -> Dispatcher:
    dp = Dispatcher()
    dp.include_router(router)
    return dp

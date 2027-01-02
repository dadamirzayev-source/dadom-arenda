"""Ежедневные сообщения. Проверка идёт раз в минуту; если сервер был выключен
в назначенный час, сообщение уйдёт в тот же день, как только он включится."""
import asyncio
from datetime import date
from html import escape

from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession

from . import notify
from .assistant import clean
from .config import config
from .db import Session
from .models import Flat, Lease, Notice, Reminder
from .notify import B, app_button, kb
from .logic import next_time
from .service import (claimed, free_flats, get_settings, leases, loan_left, loans, low_bills, now, owner_lang, pay_date, reminders, state,
                      today)
from .texts import day, days, money, t

CONTRACT_DAYS = (30, 7, 1)
FRESH = 0  # дней: пишем только по сегодняшнему балансу. Проверили после 10:00, сообщение уйдёт в ту же минуту


async def once(s: AsyncSession, key: str, tg_id: int, text: str, markup=None) -> None:
    if await s.get(Notice, key):
        return
    if await notify.send(tg_id, text, markup):
        await s.execute(insert(Notice).values(key=key).on_conflict_do_nothing())
        await s.commit()
        await asyncio.sleep(0.05)  # Telegram ограничивает частоту сообщений


def bill_rows(bills: dict, lang: str, d: date) -> list[str]:
    return [f"{t(lang, 'bill_' + k)}: {t(lang, 'bill_debt' if b['amount'] < 0 else 'bill_left', sum=money(abs(b['amount']), 'UZS', lang))}"
            f" ({day(date.fromisoformat(b['at'][:10]), lang, d)})" for k, b in bills.items()]


def tenant_messages(x: Lease, d: date, bill_low: int):
    """Что сегодня нужно написать арендатору: (ключ, текст, кнопка). Сумму аренды не пишем, только дату."""
    u, b = x.tenant, state(x)
    flat = x.flat.title
    pay = kb([B(text=t(u.lang, "i_paid"), callback_data=f"claim:{x.id}")], [app_button(u.lang)])
    due = pay_date(x)
    if not claimed(x):
        if b.overdue_days > 0:
            yield "overdue", t(u.lang, "overdue", date=day(b.overdue_since, u.lang, d), days=days(b.overdue_days, u.lang), flat=flat), pay
        elif b.debt or due == d:
            yield "today", t(u.lang, "today", flat=flat), pay if b.debt else None
        elif due and (due - d).days == u.remind_days:
            yield "soon", t(u.lang, "soon", days=days(u.remind_days, u.lang), date=day(due, u.lang, d), flat=flat), None
    if low := low_bills(x.flat, bill_low, FRESH):
        yield "bills", t(u.lang, "bill_low", rows="@", flat=flat).replace("@", "\n".join(bill_rows(low, u.lang, d)), 1), kb([app_button(u.lang)])
    if x.end:
        left = (x.end - d).days
        ask = kb([B(text=t(u.lang, "ask_renew"), callback_data=f"renew:{x.id}")])
        if left in CONTRACT_DAYS:
            yield "contract", t(u.lang, "contract", date=day(x.end, u.lang, d), days=days(left, u.lang), flat=flat), ask
        elif left == 0:
            yield "contract", t(u.lang, "contract_today", flat=flat), ask


async def digest(s: AsyncSession, lang: str, on: dict[str, bool], bill_low: int = 0) -> str:
    """Сводка отцу. on: какие разделы он включил."""
    d = today()
    every = await leases(s)
    active = [x for x in every if x.status == "active"]
    parts: list[tuple[str, list[str]]] = []

    def add(key: str, title: str, rows: list[str]):
        if on.get(key, True) and rows:
            parts.append((t(lang, title), rows))

    def who(x: Lease) -> str:
        return t(lang, "row", name=x.tenant_name, flat=x.flat.title)

    def sum_(x: Lease, n: int) -> str:
        return f"<b>{money(n, x.currency, lang)}</b>"

    def until(end: date) -> str:
        left = (end - d).days
        if left < 0:
            return t(lang, "expired", date=day(end, lang, d))
        return t(lang, "till", date=day(end, lang, d), days=days(left, lang)) if left else t(lang, "last_day")

    st = {x.id: state(x) for x in every}
    tasks = []
    for r in await reminders(s):
        at = r.at.astimezone(config.tz)
        if r.sent or at.date() <= d:
            place = f", {r.flat.title}" if r.flat else ""
            tasks.append(escape(r.text + place, quote=False) + (f": {t(lang, 'not_done')}" if r.sent else f", {at:%H:%M}"))
    owed = [t(lang, x.side + "_due", name=x.person, sum=money(loan_left(x), x.currency, lang), date=day(x.due, lang, d))
            for x in await loans(s) if x.due and (x.due - d).days <= 3 and loan_left(x)]
    add("claims", "d_claims", [f"{who(x)}: {sum_(x, c.amount)}" for x in active if (c := claimed(x))])
    late = sorted((x for x in every if st[x.id].overdue_days > 0), key=lambda x: -st[x.id].overdue_days)
    add("overdue", "d_overdue", [f"{who(x)}: {sum_(x, st[x.id].debt)}, {days(st[x.id].overdue_days, lang)}"
                                 + ("" if x.status == "active" else f" ({t(lang, 'left_flat')})") for x in late])
    add("today", "d_today", [f"{who(x)}: {sum_(x, st[x.id].debt)}" for x in active
                             if st[x.id].debt and not st[x.id].overdue_days])
    soon = sorted((x for x in active if st[x.id].next_due and (st[x.id].next_due - d).days <= 3),
                  key=lambda x: st[x.id].next_due)
    add("soon", "d_soon", [f"{day(st[x.id].next_due, lang, d)}, {who(x)}: {sum_(x, st[x.id].next_amount)}" for x in soon])
    add("contracts", "d_contracts", [f"{who(x)}: {until(x.end)}" for x in sorted(
        (x for x in active if x.end and (x.end - d).days <= 30), key=lambda x: x.end)])
    add("tasks", "d_tasks", tasks)
    add("loans", "d_loans", owed)
    add("bills", "d_bills", [f"{t(lang, 'flat_row', flat=f.title)}, {row}" for f in await s.scalars(select(Flat).where(~Flat.archived).order_by(Flat.id))
                             for row in bill_rows(low_bills(f, bill_low), lang, d)])
    calm = not parts
    add("free", "d_free", [t(lang, "flat_row", flat=f.title) for f in await free_flats(s)])
    if on.get("debt", True):
        total = {c: sum(st[x.id].debt for x in every if x.currency == c) for c in ("UZS", "USD")}
        rows = [f"<b>{money(n, c, lang)}</b>" for c, n in total.items() if n]
        add("debt", "d_debt", [" + ".join(rows)] if rows else [])

    head = t(lang, "d_title", date=day(d, lang, d)) + ("\n\n" + t(lang, "d_calm") if calm else "")
    text = "\n\n".join([head] + [title + ":\n" + "\n".join("• " + r for r in rows) for title, rows in parts])
    # Telegram не принимает больше 4096 знаков; режем по строке, чтобы не порвать разметку
    while len(text) > 4000:
        text = text.rsplit("\n", 1)[0]
    return text


async def remind(s: AsyncSession) -> None:
    lang = await owner_lang(s)
    for r in await reminders(s, ~Reminder.sent, Reminder.at <= now()):
        text = t(lang, "remind_flat", text=r.text, flat=r.flat.title) if r.flat else t(lang, "remind", text=r.text)
        if not await notify.send(config.owner_id, text, kb(
                [B(text=t(lang, "r_done"), callback_data=f"r_done:{r.id}")],
                [B(text=t(lang, "r_hour"), callback_data=f"r_hour:{r.id}"), B(text=t(lang, "r_day"), callback_data=f"r_day:{r.id}")])):
            continue
        if r.repeat == "none":
            r.sent = True
        else:
            r.at = next_time(r.at.astimezone(config.tz), r.repeat, r.day, now())
        await s.commit()


async def tick() -> None:
    clock, d = now().strftime("%H:%M"), today()
    async with Session() as s:
        await remind(s)
        cfg = await get_settings(s)
        key = f"digest:{d}"
        if clock >= cfg["digest_time"] and not await s.get(Notice, key):
            lang = await owner_lang(s)
            text = await digest(s, lang, cfg["sections"], cfg["bill_low"])
            await s.commit()
            await once(s, key, config.owner_id, text, kb([app_button(lang)]))
        if clock >= "04:00" and not await s.get(Notice, f"clean:{d}"):
            await clean(s)
            s.add(Notice(key=f"clean:{d}"))
            await s.commit()
        if clock >= cfg["tenant_time"]:
            for x in await leases(s, Lease.status == "active", Lease.tenant_id.is_not(None)):
                for kind, text, markup in tenant_messages(x, d, cfg["bill_low"]):
                    await once(s, f"{kind}:{x.id}:{d}", x.tenant.tg_id, text, markup)
            await s.commit()


async def loop() -> None:
    while True:
        try:
            await tick()
        except Exception as e:  # цикл обязан жить дальше
            notify.log.exception("Ошибка напоминаний")
            await notify.alert(f"напоминания: {type(e).__name__}: {e}")
        await asyncio.sleep(60)

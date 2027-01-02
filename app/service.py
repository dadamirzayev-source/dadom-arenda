"""Действия с базой, общие для бота, приложения и напоминаний."""
from datetime import date, datetime

from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from .config import config
from .logic import Balance, balance, dues_until, iter_due
from .models import Charge, Flat, Lease, Loan, Log, Payment, Reminder, Setting, User

DEFAULTS = {
    "digest_time": "09:00",
    "tenant_time": "10:00",
    "phone": "",
    "bill_low": 50_000,  # сумы: ниже этого баланса коммуналки напоминаем пополнить
    "sections": {k: True for k in ("claims", "overdue", "today", "soon", "contracts", "tasks", "loans", "bills", "free", "debt")},
}

FULL = (selectinload(Lease.flat), selectinload(Lease.tenant), selectinload(Lease.charges),
        selectinload(Lease.payments), selectinload(Lease.meters))


def now() -> datetime:
    return datetime.now(config.tz)


def today() -> date:
    return now().date()


async def get_user(s: AsyncSession, tg_id: int, name: str = "", code: str | None = None) -> User:
    # Приложение шлёт несколько запросов сразу, поэтому вставка терпит повтор
    await s.execute(insert(User).values(tg_id=tg_id, name=name, lang="uz" if code == "uz" else "ru", remind_days=3)
                    .on_conflict_do_nothing(index_elements=["tg_id"]))
    user = await s.scalar(select(User).where(User.tg_id == tg_id))
    if name and user.name != name:
        user.name = name
    return user


async def owner_lang(s: AsyncSession) -> str:
    return await s.scalar(select(User.lang).where(User.tg_id == config.owner_id)) or "ru"


async def get_settings(s: AsyncSession) -> dict:
    saved = {r.key: r.value for r in await s.scalars(select(Setting))}
    out = {**DEFAULTS, **saved}
    out["sections"] = {k: out["sections"].get(k, v) for k, v in DEFAULTS["sections"].items()}
    return out


async def save_settings(s: AsyncSession, values: dict) -> None:
    for k, v in values.items():
        await s.merge(Setting(key=k, value=v))


def log(s: AsyncSession, tg_id: int, action: str, **data) -> None:
    s.add(Log(tg_id=tg_id, action=action, data=data))


async def add_charges(s: AsyncSession, lease: Lease) -> None:
    """Дописывает начисления, срок которых уже наступил. Повторный вызов безопасен."""
    if lease.status != "active" or not lease.price:  # без цены начислять нечего
        return
    until = min(today(), lease.end) if lease.end else today()
    rows = [dict(lease_id=lease.id, due=d, amount=lease.price)
            for d in dues_until(lease.bill_from, lease.pay_day, until)]
    if rows:
        await s.execute(insert(Charge).values(rows).on_conflict_do_nothing(index_elements=["lease_id", "due"]))


async def leases(s: AsyncSession, *where) -> list[Lease]:
    q = select(Lease).where(*where).order_by(Lease.id).options(*FULL)
    for lease in (await s.scalars(q)).all():
        await add_charges(s, lease)
    await s.flush()
    return list((await s.scalars(q.execution_options(populate_existing=True))).all())


async def one_lease(s: AsyncSession, *where) -> Lease | None:
    return next(iter(await leases(s, *where)), None)


def paid(lease: Lease) -> int:
    return sum(p.amount for p in lease.payments if p.status == "confirmed")


def claimed(lease: Lease) -> Payment | None:
    return next((p for p in lease.payments if p.status == "claimed"), None)


def state(lease: Lease) -> Balance:
    return balance([(c.due, c.amount) for c in lease.charges], paid(lease), today(), lease.price,
                   lease.bill_from, lease.pay_day, lease.end, lease.status == "active")


def pay_date(lease: Lease) -> date | None:
    """Ближайший день оплаты. Известен и тогда, когда цену не указали."""
    b = state(lease)
    if b.next_due or lease.price or lease.status != "active":
        return b.next_due
    d = next(iter_due(max(lease.bill_from, today()), lease.pay_day))
    return None if lease.end and d > lease.end else d


def low_bills(flat: Flat, limit: int, fresh: int | None = None) -> dict[str, dict]:
    """Коммуналка, которую пора пополнить. fresh: не старше стольких дней, чтобы не напоминать по забытым данным."""
    return {k: b for k, b in flat.balances.items() if b["amount"] < limit
            and (fresh is None or (today() - date.fromisoformat(b["at"][:10])).days <= fresh)}


def to_pay(lease: Lease) -> int:
    """Сколько просить сейчас: долг, а если его нет, то ближайшую оплату."""
    b = state(lease)
    return b.debt or b.next_amount


async def link_by_phone(s: AsyncSession, user: User) -> list[Lease]:
    """Подключает человека к действующим договорам с его подтверждённым номером."""
    if not user.phone:
        return []
    found = await leases(s, Lease.status == "active", Lease.tenant_phone == user.phone, Lease.tenant_id.is_(None))
    for lease in found:
        lease.tenant = user
    await s.flush()
    return found


async def loans(s: AsyncSession, *where) -> list[Loan]:
    return list((await s.scalars(select(Loan).where(~Loan.cancelled, *where).options(selectinload(Loan.returns))
                                 .order_by(Loan.id).execution_options(populate_existing=True))).all())


def loan_left(x: Loan) -> int:
    return x.amount - sum(r.amount for r in x.returns if not r.cancelled)


async def reminders(s: AsyncSession, *where) -> list[Reminder]:
    return list((await s.scalars(select(Reminder).where(Reminder.status == "active", *where)
                                 .options(selectinload(Reminder.flat)).order_by(Reminder.at))).all())


async def free_flats(s: AsyncSession) -> list[Flat]:
    busy = select(Lease.flat_id).where(Lease.status == "active")
    return list((await s.scalars(select(Flat).where(~Flat.archived, Flat.id.not_in(busy)).order_by(Flat.id))).all())

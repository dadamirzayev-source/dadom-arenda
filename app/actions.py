"""Оплаты и завершение аренды. Используются и кнопками бота, и приложением."""
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from . import notify
from .models import Lease, Payment
from .service import claimed, leases, link_by_phone, log, one_lease, owner_lang, state, to_pay, today
from .texts import day, money, t


class Refuse(Exception):
    """Действие невозможно. Код показывает приложение, текст пишет бот."""


async def claim(s: AsyncSession, lease: Lease, amount: int | None = None) -> Payment:
    # Блокировка строки договора: двойное нажатие не создаст две заявки
    await s.execute(select(Lease.id).where(Lease.id == lease.id).with_for_update())
    lease = await one_lease(s, Lease.id == lease.id)
    if claimed(lease):
        raise Refuse("claim_wait")
    amount = amount or to_pay(lease)
    if not amount:
        raise Refuse("claim_none")
    p = Payment(lease_id=lease.id, amount=amount, paid_on=today(), status="claimed")
    s.add(p)
    lang = await owner_lang(s)
    await s.commit()
    await notify.claim_to_owner(p, lease, lang)
    return p


async def settle(s: AsyncSession, payment_id: int, by: int, amount: int | None = None, ok: bool = True) -> Payment:
    p = await s.scalar(select(Payment).where(Payment.id == payment_id).with_for_update())
    if not p or p.status != "claimed":
        raise Refuse("claim_old")
    p.amount = amount or p.amount
    p.status = "confirmed" if ok else "rejected"
    log(s, by, "payment_" + p.status, payment=p.id, lease=p.lease_id, amount=p.amount)
    await s.commit()
    lease = await one_lease(s, Lease.id == p.lease_id)
    await s.commit()
    if ok:
        await notify.paid_to_tenant(lease.tenant, lease, p.amount, state(lease).debt)
    elif lease.tenant:
        u = lease.tenant
        await notify.send(u.tg_id, t(u.lang, "refused", sum=money(p.amount, lease.currency, u.lang)))
    return p


async def receive(s: AsyncSession, lease: Lease, amount: int, paid_on, by: int) -> None:
    """Отец сам записал полученные деньги."""
    s.add(Payment(lease_id=lease.id, amount=amount, paid_on=paid_on, status="confirmed"))
    # Заявка арендатора об этих же деньгах больше не нужна
    if (c := claimed(lease)):
        c.status = "cancelled"
    log(s, by, "payment_received", lease=lease.id, amount=amount)
    await s.commit()
    lease = await one_lease(s, Lease.id == lease.id)
    await s.commit()
    if lease.status == "active":
        await notify.paid_to_tenant(lease.tenant, lease, amount, state(lease).debt)


async def finish(s: AsyncSession, lease: Lease, returned: int, by: int) -> None:
    """Завершает аренду и отключает арендатора. История остаётся."""
    debt = state(lease).debt
    withheld = max(lease.deposit - returned, 0)
    if withheld and debt:
        s.add(Payment(lease_id=lease.id, amount=min(withheld, debt), paid_on=today(), status="confirmed", source="deposit"))
    for p in lease.payments:
        if p.status == "claimed":
            p.status = "cancelled"
    lease.status, lease.ended_on, lease.deposit_returned = "ended", today(), returned
    log(s, by, "lease_ended", lease=lease.id, returned=returned, withheld=withheld)
    await s.commit()
    if lease.tenant:
        await notify.send(lease.tenant.tg_id, t(lease.tenant.lang, "ended", flat=lease.flat.title))


async def announce_links(s: AsyncSession, found: list[Lease]) -> None:
    lang = await owner_lang(s)
    for lease in found:
        u = lease.tenant
        b = state(lease)
        line = t(u.lang, "next", date=day(b.next_due, u.lang, today()),
                 sum=money(b.next_amount, lease.currency, u.lang)) if b.next_due else ""
        await notify.linked(lease, lang, line)


async def try_link(s: AsyncSession, user) -> list[Lease]:
    found = await link_by_phone(s, user)
    await s.commit()
    await announce_links(s, found)
    return found


__all__ = ["Refuse", "claim", "settle", "receive", "finish", "try_link", "leases"]

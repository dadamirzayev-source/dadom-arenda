"""Деньги: полученная аренда, долги с людьми, отчёт. И напоминания."""
from datetime import date, datetime, time
from typing import Annotated, Literal

from fastapi import APIRouter, HTTPException, Query
from pydantic import BaseModel, Field, StringConstraints
from sqlalchemy import select
from sqlalchemy.orm import selectinload

from .api import Amount, Boss, S, need_flat, totals
from .config import config
from .logic import guess_currency, month_back
from .models import Lease, Loan, LoanReturn, Payment, Reminder
from .service import leases, loan_left, loans, log, now, reminders, state, today
from .views import loan_out, reminder_out

money_api = APIRouter(prefix="/api")
Currency = Literal["USD", "UZS"] | None
Note = Annotated[str, StringConstraints(strip_whitespace=True, max_length=1000)]


class LoanIn(BaseModel):
    side: Literal["lent", "borrowed"]
    person: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=200)]
    amount: Amount
    currency: Currency = None
    on: date | None = None
    due: date | None = None
    note: Note = ""


class ReturnIn(BaseModel):
    amount: Amount
    on: date | None = None


class ReminderIn(BaseModel):
    text: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=500)]
    date: date
    time: Annotated[str, StringConstraints(pattern=r"^([01]\d|2[0-3]):[0-5]\d$")]
    repeat: Literal["none", "week", "month", "year"] = "none"
    flat_id: int | None = None


async def rent_payments(s, *where) -> list[Payment]:
    return list((await s.scalars(select(Payment).where(Payment.status == "confirmed", *where)
                                 .options(selectinload(Payment.lease).selectinload(Lease.flat))
                                 .order_by(Payment.paid_on.desc(), Payment.id.desc()))).all())


# ---------- оплаты аренды ----------

@money_api.get("/ledger")
async def ledger(w: Boss, s: S):
    """Полученная аренда, новое сверху."""
    return [dict(id=p.id, on=p.paid_on, amount=p.amount, source=p.source, currency=p.lease.currency, flat_id=p.lease.flat_id,
                 flat=p.lease.flat.title, name=p.lease.tenant_name) for p in (await rent_payments(s))[:200]]


# ---------- долги ----------

async def need_loan(s, loan_id: int, lock: bool = False) -> Loan:
    if lock:  # два возврата подряд не должны превысить долг
        await s.execute(select(Loan.id).where(Loan.id == loan_id).with_for_update())
    x = next(iter(await loans(s, Loan.id == loan_id)), None)
    if not x:
        raise HTTPException(404, "not_found")
    return x


@money_api.get("/loans")
async def loan_list(w: Boss, s: S):
    return [loan_out(x) for x in await loans(s)]


@money_api.post("/loans", status_code=201)
async def loan_add(body: LoanIn, w: Boss, s: S):
    on = body.on or today()
    if body.due and body.due < on:
        raise HTTPException(422, "dates")
    x = Loan(**body.model_dump() | dict(currency=body.currency or guess_currency(body.amount), on=on))
    s.add(x)
    await s.commit()
    return loan_out(await need_loan(s, x.id), True)


@money_api.get("/loans/{loan_id}")
async def loan_one(loan_id: int, w: Boss, s: S):
    return loan_out(await need_loan(s, loan_id), True)


@money_api.post("/loans/{loan_id}/returns", status_code=201)
async def loan_return(loan_id: int, body: ReturnIn, w: Boss, s: S):
    x = await need_loan(s, loan_id, True)
    if body.amount > loan_left(x):
        raise HTTPException(422, "loan_over")
    s.add(LoanReturn(loan_id=x.id, amount=body.amount, on=body.on or today()))
    await s.commit()
    return loan_out(await need_loan(s, loan_id), True)


@money_api.delete("/loans/{loan_id}/returns/{return_id}")
async def return_cancel(loan_id: int, return_id: int, w: Boss, s: S):
    r = await s.get(LoanReturn, return_id)
    if not r or r.loan_id != loan_id or r.cancelled:
        raise HTTPException(404, "not_found")
    r.cancelled = True
    log(s, w.user.tg_id, "return_cancelled", loan=loan_id, amount=r.amount)
    await s.commit()
    return loan_out(await need_loan(s, loan_id), True)


@money_api.delete("/loans/{loan_id}")
async def loan_cancel(loan_id: int, w: Boss, s: S):
    x = await need_loan(s, loan_id)
    x.cancelled = True
    log(s, w.user.tg_id, "loan_cancelled", loan=x.id, person=x.person, amount=x.amount)
    await s.commit()
    return {"ok": True}


# ---------- напоминания ----------

async def reminder_data(s, body: ReminderIn) -> dict:
    if body.flat_id:
        await need_flat(s, body.flat_id)
    at = datetime.combine(body.date, time.fromisoformat(body.time), config.tz)
    if at <= now():
        raise HTTPException(422, "past")
    return dict(text=body.text, at=at, day=at.day, repeat=body.repeat, flat_id=body.flat_id, sent=False)


async def need_reminder(s, rid: int) -> Reminder:
    r = next(iter(await reminders(s, Reminder.id == rid)), None)
    if not r:
        raise HTTPException(404, "not_found")
    return r


@money_api.post("/reminders", status_code=201)
async def reminder_add(body: ReminderIn, w: Boss, s: S):
    r = Reminder(**await reminder_data(s, body))
    s.add(r)
    await s.commit()
    return reminder_out(await need_reminder(s, r.id))


@money_api.put("/reminders/{rid}")
async def reminder_edit(rid: int, body: ReminderIn, w: Boss, s: S):
    r = await need_reminder(s, rid)
    for k, v in (await reminder_data(s, body)).items():
        setattr(r, k, v)
    await s.commit()
    await s.refresh(r, ["flat"])
    return reminder_out(r)


@money_api.post("/reminders/{rid}/done")
async def reminder_done(rid: int, w: Boss, s: S):
    (await need_reminder(s, rid)).status = "done"
    await s.commit()
    return {"ok": True}


@money_api.delete("/reminders/{rid}")
async def reminder_del(rid: int, w: Boss, s: S):
    (await need_reminder(s, rid)).status = "deleted"
    await s.commit()
    return {"ok": True}


# ---------- отчёт ----------

@money_api.get("/report")
async def report(w: Boss, s: S, month: Annotated[str | None, Query(pattern=r"^20\d\d-(0[1-9]|1[0-2])$")] = None):
    start = date.fromisoformat(month + "-01") if month else today().replace(day=1)
    first, end = month_back(start, 5), month_back(start, -1)
    rent = await rent_payments(s, Payment.paid_on >= first, Payment.paid_on < end)
    rows = [(p.paid_on, p.lease.currency, p.amount, p.lease.flat.title) for p in rent]

    def total(items):
        return totals((r[1], r[2]) for r in items)

    def between(a, b):
        return [r for r in rows if a <= r[0] < b]

    this = between(start, end)
    months = [{"month": f"{month_back(start, i):%Y-%m}", "in": total(between(month_back(start, i), month_back(start, i - 1)))} for i in range(5, -1, -1)]
    active = await leases(s, Lease.status == "active")
    await s.commit()
    every = await loans(s)
    return {
        "month": f"{start:%Y-%m}", "in": total(this), "months": months,
        "flats": [{"flat": f, "in": total(r for r in this if r[3] == f)} for f in sorted({r[3] for r in this})],
        "expected": totals((x.currency, x.price) for x in active),
        "rent_debt": totals((x.currency, state(x).debt) for x in await leases(s)),
        "deposits": totals((x.currency, x.deposit) for x in active),
        "lent": totals((x.currency, loan_left(x)) for x in every if x.side == "lent"),
        "borrowed": totals((x.currency, loan_left(x)) for x in every if x.side == "borrowed"),
    }

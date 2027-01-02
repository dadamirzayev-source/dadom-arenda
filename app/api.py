from datetime import date
from typing import Annotated, Literal

from cryptography.fernet import InvalidToken
from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile
from fastapi.responses import FileResponse, Response
from pydantic import BaseModel, Field, StringConstraints, field_validator, model_validator
from sqlalchemy import delete, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from . import actions, notify, photos
from .auth import Who, staff, who
from .config import config
from .db import get_session
from .logic import guess_currency, normalize_phone
from .models import Cabinet, Entry, Flat, Lease, Meter, Payment, Reminder, User
from .service import (add_charges, claimed, free_flats, get_settings, leases, loan_left, loans, log, one_lease,
                      owner_lang, paid, reminders, save_settings, state, to_pay, today)
from .views import entries, entry_out, loan_out, reminder_out
from .texts import day, money, t
from .vault import vault

api = APIRouter(prefix="/api")
S = Annotated[AsyncSession, Depends(get_session)]
Me = Annotated[Who, Depends(who)]
Boss = Annotated[Who, Depends(staff)]
Text = Annotated[str, StringConstraints(strip_whitespace=True, max_length=300)]
Amount = Annotated[int, Field(gt=0, le=10**12)]
KINDS = ("electricity", "gas", "water", "hot_water", "sdh", "waste", "other")
Time = Annotated[str, StringConstraints(pattern=r"^([01]\d|2[0-3]):[0-5]\d$")]


# ---------- что приходит ----------

class MeIn(BaseModel):
    lang: Literal["ru", "uz"] | None = None
    remind_days: Literal[1, 3, 5] | None = None
    text_size: Literal[1, 2, 3] | None = None


class FlatIn(BaseModel):
    title: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=120)]
    address: Text = ""
    cadastre: Annotated[str, StringConstraints(strip_whitespace=True, max_length=60)] = ""
    note: Annotated[str, StringConstraints(strip_whitespace=True, max_length=2000)] = ""
    accounts: dict[str, Annotated[str, StringConstraints(strip_whitespace=True, max_length=60)]] = {}

    @field_validator("accounts")
    @classmethod
    def known(cls, v):
        return {k: n for k, n in v.items() if k in KINDS and n}


class LeaseBase(BaseModel):
    """Сдать можно и с пустыми полями, остальное дописывают потом. Цена 0: не указана, оплаты не начисляются."""
    tenant_name: Annotated[str, StringConstraints(strip_whitespace=True, max_length=200)] = ""
    tenant_phone: str = ""
    end: date | None = None
    pay_day: int | None = Field(None, ge=1, le=31)
    price: int = Field(0, ge=0, le=10**12)
    currency: Literal["USD", "UZS"] | None = None
    deposit: int = Field(0, ge=0, le=10**12)
    registered: bool = False
    registered_until: date | None = None
    note: Annotated[str, StringConstraints(strip_whitespace=True, max_length=2000)] = ""

    @field_validator("tenant_phone")
    @classmethod
    def phone(cls, v):
        v = normalize_phone(v)
        if v in ("", "998"):  # в поле остался только код страны
            return ""
        if not 11 <= len(v) <= 15:  # начали писать и не закончили: это опечатка
            raise ValueError("phone")
        return v


class LeaseIn(LeaseBase):
    start: date | None = None

    @model_validator(mode="after")
    def order(self):
        if self.start and self.end and self.end < self.start:
            raise ValueError("end before start")
        return self


class LeaseEdit(LeaseBase):
    pass


class PayIn(BaseModel):
    amount: Amount
    paid_on: date | None = None


class ClaimIn(BaseModel):
    amount: Amount | None = None


class EndIn(BaseModel):
    returned: int = Field(ge=0, le=10**12)


class MessageIn(BaseModel):
    text: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=1500)]
    broken: bool = False


class SettingsIn(BaseModel):
    digest_time: Time
    tenant_time: Time
    phone: str = ""
    sections: dict[str, bool]


# ---------- что уходит ----------

def meter_out(m: Meter) -> dict:
    return dict(id=m.id, kind=m.kind, stage=m.stage, value=m.value, photo=bool(m.photo))


def pay_out(p: Payment) -> dict:
    return dict(id=p.id, amount=p.amount, paid_on=p.paid_on, status=p.status, source=p.source)


def lease_out(x: Lease, full: bool = False) -> dict:
    b = state(x)
    c = claimed(x)
    out = dict(id=x.id, flat_id=x.flat_id, flat=x.flat.title, photo=x.flat.photo, tenant_name=x.tenant_name, tenant_phone=x.tenant_phone,
               connected=x.tenant_id is not None, start=x.start, end=x.end, pay_day=x.pay_day, currency=x.currency,
               price=x.price, deposit=x.deposit, registered=x.registered, registered_until=x.registered_until,
               status=x.status, ended_on=x.ended_on, deposit_returned=x.deposit_returned, debt=b.debt,
               overdue_since=b.overdue_since, overdue_days=b.overdue_days, next_due=b.next_due,
               next_amount=b.next_amount, claim=pay_out(c) if c else None)
    if full:
        out |= dict(note=x.note, document=dict(front=bool(x.doc_front), back=bool(x.doc_back)), meters=[meter_out(m) for m in x.meters], paid=paid(x),
                    payments=[pay_out(p) for p in x.payments if p.status != "cancelled"][:36])
    return out


def flat_out(f: Flat) -> dict:
    return dict(id=f.id, title=f.title, address=f.address, cadastre=f.cadastre, note=f.note, accounts=f.accounts, balances=f.balances, photo=f.photo)


def tenant_out(x: Lease) -> dict:
    """Арендатор не видит кадастр, примечания отца и чужие договоры."""
    b = state(x)
    c = claimed(x)
    return dict(id=x.id, flat=x.flat.title, address=x.flat.address, accounts=x.flat.accounts, start=x.start, end=x.end,
                currency=x.currency, price=x.price, deposit=x.deposit, debt=b.debt, overdue_days=b.overdue_days,
                overdue_since=b.overdue_since, next_due=b.next_due, next_amount=b.next_amount, to_pay=to_pay(x),
                claim=pay_out(c) if c else None, meters=[meter_out(m) for m in x.meters if m.stage == "in"],
                payments=[pay_out(p) for p in x.payments if p.status in ("confirmed", "rejected")][:12])


def totals(pairs) -> dict:
    out = {"UZS": 0, "USD": 0}
    for cur, n in pairs:
        out[cur] += n
    return out


async def need_lease(s, lease_id: int, *where) -> Lease:
    x = await one_lease(s, Lease.id == lease_id, *where)
    if not x:
        raise HTTPException(404, "not_found")
    return x


async def need_flat(s, flat_id: int) -> Flat:
    f = await s.get(Flat, flat_id)
    if not f or f.archived:
        raise HTTPException(404, "not_found")
    return f


# ---------- общее ----------

async def me_out(w: Who, s) -> dict:
    return dict(staff=w.staff, name=w.user.name, lang=w.user.lang, remind_days=w.user.remind_days, today=today(),
                text_size=w.user.text_size or (2 if w.user.tg_id == config.owner_id else 1),
                ai=w.staff and bool(config.ai_key), bot=await notify.username(), phone_known=bool(w.user.phone))


@api.get("/me")
async def me(w: Me, s: S):
    return await me_out(w, s)


@api.patch("/me")
async def me_edit(body: MeIn, w: Me, s: S):
    if body.lang:
        w.user.lang = body.lang
    if body.remind_days:
        w.user.remind_days = body.remind_days
    if body.text_size:
        w.user.text_size = body.text_size
    s.add(w.user)
    await s.commit()
    return await me_out(w, s)


@api.get("/photos/{meter_id}")
async def photo(meter_id: int, w: Me, s: S):
    m = await s.get(Meter, meter_id)
    if m and not w.staff:
        x = await one_lease(s, Lease.id == m.lease_id, Lease.tenant_id == w.user.id, Lease.status == "active")
        m = m if x and m.stage == "in" else None
    if not m or not m.photo or not (photos.FOLDER / m.photo).exists():
        raise HTTPException(404, "not_found")
    return FileResponse(photos.FOLDER / m.photo, media_type="image/jpeg", headers={"Cache-Control": "private, max-age=86400"})


# ---------- отец ----------

@api.get("/home")
async def home(w: Boss, s: S):
    every = await leases(s)
    await s.commit()
    active = [x for x in every if x.status == "active"]
    rows = [lease_out(x) for x in every if x.status == "active" or state(x).debt]
    return dict(leases=rows, free=[flat_out(f) for f in await free_flats(s)],
                monthly=totals((x.currency, x.price) for x in active),
                debt=totals((x.currency, state(x).debt) for x in every),
                deposits=totals((x.currency, x.deposit) for x in active),
                loans=[loan_out(x) for x in await loans(s) if loan_left(x)],
                reminders=[reminder_out(r) for r in await reminders(s)])


@api.get("/flats")
async def flats(w: Boss, s: S):
    active = {x.flat_id: lease_out(x) for x in await leases(s, Lease.status == "active")}
    await s.commit()
    rows = await s.scalars(select(Flat).where(~Flat.archived).order_by(Flat.id))
    return [flat_out(f) | {"lease": active.get(f.id)} for f in rows]


@api.post("/flats", status_code=201)
async def flat_add(body: FlatIn, w: Boss, s: S):
    f = Flat(**body.model_dump())
    s.add(f)
    await s.commit()
    return flat_out(f)


@api.get("/flats/{flat_id}")
async def flat_one(flat_id: int, w: Boss, s: S):
    f = await need_flat(s, flat_id)
    rows = await leases(s, Lease.flat_id == flat_id)
    await s.commit()
    from .cabinets import of_flat
    return flat_out(f) | dict(cabinets=await of_flat(s, flat_id), lease=next((lease_out(x, True) for x in rows if x.status == "active"), None),
                              reminders=[reminder_out(r) for r in await reminders(s, Reminder.flat_id == flat_id)],
                              entries=[entry_out(e) for e in await entries(s, Entry.flat_id == flat_id)][:20],
                              history=[lease_out(x, True) for x in reversed(rows) if x.status == "ended"])


@api.put("/flats/{flat_id}")
async def flat_edit(flat_id: int, body: FlatIn, w: Boss, s: S):
    f = await need_flat(s, flat_id)
    for k, v in body.model_dump(exclude_none=True).items():
        setattr(f, k, v)
    log(s, w.user.tg_id, "flat_edited", flat=f.id)
    await s.commit()
    return flat_out(f)


@api.delete("/flats/{flat_id}")
async def flat_hide(flat_id: int, w: Boss, s: S):
    f = await need_flat(s, flat_id)
    if await one_lease(s, Lease.flat_id == flat_id, Lease.status == "active"):
        raise HTTPException(409, "flat_busy")
    f.archived = True
    await s.execute(delete(Cabinet).where(Cabinet.flat_id == flat_id))
    log(s, w.user.tg_id, "flat_archived", flat=f.id)
    await s.commit()
    return {"ok": True}


async def _set_photo(s, f: Flat, name: str | None) -> dict:
    old, f.photo = f.photo, name
    await s.commit()
    if old:
        (photos.FOLDER / old).unlink(missing_ok=True)
    return flat_out(f)


@api.post("/flats/{flat_id}/photo")
async def flat_photo_set(flat_id: int, w: Boss, s: S, photo: Annotated[UploadFile, File()]):
    f = await need_flat(s, flat_id)
    try:
        name = await photos.save(await photo.read(photos.MAX_BYTES + 1), 1000)
    except ValueError:
        raise HTTPException(422, "photo_bad")
    return await _set_photo(s, f, name)


@api.delete("/flats/{flat_id}/photo")
async def flat_photo_del(flat_id: int, w: Boss, s: S):
    return await _set_photo(s, await need_flat(s, flat_id), None)


@api.get("/flats/{flat_id}/photo")
async def flat_photo(flat_id: int, w: Boss, s: S):
    f = await need_flat(s, flat_id)
    if not f.photo or not (photos.FOLDER / f.photo).exists():
        raise HTTPException(404, "not_found")
    return FileResponse(photos.FOLDER / f.photo, media_type="image/jpeg", headers={"Cache-Control": "private, no-cache"})


@api.post("/flats/{flat_id}/lease", status_code=201)
async def lease_add(flat_id: int, body: LeaseIn, w: Boss, s: S):
    await need_flat(s, flat_id)
    data = body.model_dump()
    data["currency"] = body.currency or guess_currency(body.price or body.deposit)
    data["start"] = start = body.start or today()
    if body.end and body.end < start:
        raise HTTPException(422, "dates")
    data["pay_day"] = body.pay_day or start.day
    data["tenant_name"] = body.tenant_name or t(w.user.lang, "no_name")
    if not body.registered:
        data["registered_until"] = None
    x = Lease(flat_id=flat_id, bill_from=max(start, today()), status="active", **data)
    s.add(x)
    try:
        await s.flush()
    except IntegrityError:
        await s.rollback()
        raise HTTPException(409, "flat_busy")
    log(s, w.user.tg_id, "lease_added", lease=x.id, price=x.price, currency=x.currency)
    await s.commit()
    # Если этот человек уже подтвердил номер раньше, подключаем сразу
    if body.tenant_phone and (known := await s.scalar(select(User).where(User.phone == body.tenant_phone))):
        await actions.try_link(s, known)
    out = lease_out(await need_lease(s, x.id), True)
    await s.commit()
    return out


@api.patch("/leases/{lease_id}")
async def lease_edit(lease_id: int, body: LeaseEdit, w: Boss, s: S):
    x = await need_lease(s, lease_id, Lease.status == "active")
    if body.end and body.end < x.start:
        raise HTTPException(422, "dates")
    before = (x.end, x.price)
    data = body.model_dump()
    data["pay_day"] = body.pay_day or x.pay_day
    data["tenant_name"] = body.tenant_name or t(w.user.lang, "no_name")
    # Валюту меняем, только пока по договору не было ни цены, ни денег
    cur = data.pop("currency")
    if cur and not x.price and not x.charges and not x.payments:
        x.currency = cur
    if body.price and not x.price:
        # Цену дописали позже: начисляем с этого месяца, старых долгов не появляется
        x.bill_from = max(x.bill_from, today().replace(day=1))
    if not body.registered:
        data["registered_until"] = None
    if data["pay_day"] != x.pay_day and x.charges:
        # Новый день действует со следующего месяца, иначе месяц начислится дважды
        last = x.charges[-1].due
        x.bill_from = date(last.year + last.month // 12, last.month % 12 + 1, 1)
    if body.tenant_phone != x.tenant_phone:
        x.tenant = None
    for c in x.charges:
        if c.due >= today():
            c.amount = body.price
    for k, v in data.items():
        setattr(x, k, v)
    log(s, w.user.tg_id, "lease_edited", lease=x.id, price=x.price, end=str(x.end))
    await s.flush()
    await add_charges(s, x)
    await s.commit()
    if x.tenant_id is None:
        if x.tenant_phone and (known := await s.scalar(select(User).where(User.phone == x.tenant_phone))):
            await actions.try_link(s, known)
    elif x.price and before != (x.end, x.price):
        u = x.tenant
        await notify.send(u.tg_id, t(u.lang, "renewed", flat=x.flat.title, sum=money(x.price, x.currency, u.lang),
                                     until=day(x.end, u.lang) if x.end else t(u.lang, "open_ended")))
    out = lease_out(await need_lease(s, lease_id), True)
    await s.commit()
    return out


@api.post("/leases/{lease_id}/end")
async def lease_end(lease_id: int, body: EndIn, w: Boss, s: S):
    x = await need_lease(s, lease_id, Lease.status == "active")
    if body.returned > x.deposit:
        raise HTTPException(422, "too_much")
    await actions.finish(s, x, body.returned, w.user.tg_id)
    return {"ok": True}


@api.post("/leases/{lease_id}/payments", status_code=201)
async def pay_add(lease_id: int, body: PayIn, w: Boss, s: S):
    x = await need_lease(s, lease_id)
    await actions.receive(s, x, body.amount, body.paid_on or today(), w.user.tg_id)
    return {"ok": True}


async def _settle(s, payment_id: int, w: Who, amount=None, ok=True):
    try:
        await actions.settle(s, payment_id, w.user.tg_id, amount, ok)
    except actions.Refuse as e:
        raise HTTPException(409, str(e))
    return {"ok": True}


@api.post("/payments/{payment_id}/confirm")
async def pay_ok(payment_id: int, body: ClaimIn, w: Boss, s: S):
    return await _settle(s, payment_id, w, body.amount)


@api.post("/payments/{payment_id}/reject")
async def pay_no(payment_id: int, w: Boss, s: S):
    return await _settle(s, payment_id, w, ok=False)


@api.delete("/payments/{payment_id}")
async def pay_cancel(payment_id: int, w: Boss, s: S):
    """Ошибочная запись не стирается, а помечается отменённой."""
    p = await s.scalar(select(Payment).where(Payment.id == payment_id).with_for_update())
    if not p or p.status != "confirmed":
        raise HTTPException(404, "not_found")
    p.status = "cancelled"
    log(s, w.user.tg_id, "payment_cancelled", payment=p.id, amount=p.amount)
    await s.commit()
    return {"ok": True}


@api.get("/payments")
async def pays(w: Boss, s: S):
    rows = await s.scalars(select(Payment).where(Payment.status.in_(("claimed", "confirmed")))
                           .options(selectinload(Payment.lease).selectinload(Lease.flat))
                           .order_by(Payment.paid_on.desc(), Payment.id.desc()).limit(100))
    return [pay_out(p) | dict(lease_id=p.lease_id, flat_id=p.lease.flat_id, flat=p.lease.flat.title,
                              tenant_name=p.lease.tenant_name, currency=p.lease.currency) for p in rows]


Side = Literal["front", "back"]


async def _set_document(s, x: Lease, side: str, name: str | None, by: int) -> dict:
    old = getattr(x, "doc_" + side)
    setattr(x, "doc_" + side, name)
    log(s, by, "document_saved" if name else "document_deleted", lease=x.id, side=side)
    await s.commit()
    if old:
        (photos.FOLDER / old).unlink(missing_ok=True)
    return {"ok": True}


@api.put("/leases/{lease_id}/document/{side}")
async def document_put(lease_id: int, side: Side, w: Boss, s: S, photo: Annotated[UploadFile, File()]):
    x = await need_lease(s, lease_id)
    key = vault()
    try:
        raw = await photos.shrink(await photo.read(photos.MAX_BYTES + 1), 2000)
    except ValueError:
        raise HTTPException(422, "photo_bad")
    return await _set_document(s, x, side, photos.write(key.encrypt(raw), "enc"), w.user.tg_id)


@api.get("/leases/{lease_id}/document/{side}")
async def document_get(lease_id: int, side: Side, w: Boss, s: S):
    """Только отцу и программисту. Телефон фото у себя не сохраняет."""
    name = getattr(await need_lease(s, lease_id), "doc_" + side)
    if not name or not (photos.FOLDER / name).exists():
        raise HTTPException(404, "not_found")
    try:
        raw = vault().decrypt((photos.FOLDER / name).read_bytes())
    except InvalidToken:
        raise HTTPException(503, "vault")
    return Response(raw, media_type="image/jpeg", headers={"Cache-Control": "no-store"})


@api.delete("/leases/{lease_id}/document/{side}")
async def document_del(lease_id: int, side: Side, w: Boss, s: S):
    return await _set_document(s, await need_lease(s, lease_id), side, None, w.user.tg_id)


@api.post("/leases/{lease_id}/meters", status_code=201)
async def meter_add(lease_id: int, w: Boss, s: S, kind: Annotated[str, Form()], stage: Annotated[Literal["in", "out"], Form()] = "in",
                    value: Annotated[str, Form(max_length=40)] = "", photo: Annotated[UploadFile | None, File()] = None):
    await need_lease(s, lease_id)
    if kind not in KINDS or not (value.strip() or photo):
        raise HTTPException(422, "meter_empty")
    name = None
    if photo:
        try:
            name = await photos.save(await photo.read(photos.MAX_BYTES + 1))
        except ValueError:
            raise HTTPException(422, "photo_bad")
    m = Meter(lease_id=lease_id, kind=kind, stage=stage, value=value.strip(), photo=name)
    s.add(m)
    await s.commit()
    return meter_out(m)


@api.delete("/meters/{meter_id}")
async def meter_del(meter_id: int, w: Boss, s: S):
    m = await s.get(Meter, meter_id)
    if not m:
        raise HTTPException(404, "not_found")
    name = m.photo
    await s.delete(m)
    log(s, w.user.tg_id, "meter_deleted", lease=m.lease_id, kind=m.kind, value=m.value)
    await s.commit()
    if name:
        (photos.FOLDER / name).unlink(missing_ok=True)
    return {"ok": True}


@api.get("/settings")
async def settings(w: Boss, s: S):
    return await get_settings(s)


@api.put("/settings")
async def settings_edit(body: SettingsIn, w: Boss, s: S):
    data = body.model_dump()
    data["phone"] = normalize_phone(body.phone)
    await save_settings(s, data)
    await s.commit()
    return await get_settings(s)


# ---------- арендатор ----------

def mine(w: Who):
    return Lease.tenant_id == w.user.id, Lease.status == "active"


@api.get("/tenant")
async def tenant(w: Me, s: S):
    rows = [tenant_out(x) for x in await leases(s, *mine(w))]
    await s.commit()
    return dict(leases=rows, owner_phone=(await get_settings(s))["phone"] if rows else "")


@api.post("/tenant/{lease_id}/claim", status_code=201)
async def tenant_claim(lease_id: int, body: ClaimIn, w: Me, s: S):
    x = await need_lease(s, lease_id, *mine(w))
    try:
        await actions.claim(s, x, body.amount)
    except actions.Refuse as e:
        raise HTTPException(409, str(e))
    return {"ok": True}


@api.post("/tenant/{lease_id}/message")
async def tenant_message(lease_id: int, body: MessageIn, w: Me, s: S):
    x = await need_lease(s, lease_id, *mine(w))
    ok = await notify.send(config.owner_id, t(await owner_lang(s), "broken" if body.broken else "msg", name=x.tenant_name,
                                              phone=x.tenant_phone, flat=x.flat.title, text=body.text))
    if not ok:
        raise HTTPException(503, "telegram")
    return {"ok": True}

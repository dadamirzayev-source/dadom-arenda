"""Балансы коммуналки. Вход в кабинеты хранится здесь зашифрованным, а сам кабинет открывает телефон:
из-за границы сервер его не видит. Кто бы ни открыл приложение, новый баланс попадает сюда и виден всем."""
from datetime import timedelta
from typing import Annotated, Literal

from cryptography.fernet import Fernet, InvalidToken
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field, StringConstraints
from sqlalchemy import delete, or_, select

from . import service
from .api import Boss, S
from .config import config
from .models import Cabinet, Flat
from .service import log

cabinet_api = APIRouter(prefix="/api/cabinets")
# Какие кабинеты приложение умеет читать. Остальные добавим, когда увидим их страницы
Kind = Literal["electricity"]
EVERY, RETRY, AGAIN = timedelta(hours=20), timedelta(hours=1), timedelta(minutes=2)
# После отказа сами не повторяем: несколько неверных паролей подряд могут закрыть кабинет
STOP = ("login", "account")


def vault() -> Fernet:
    if not config.vault_key:
        raise HTTPException(503, "vault")
    return Fernet(config.vault_key)


def cabinet_out(c: Cabinet) -> dict:
    """Пароль на экраны не возвращается."""
    return dict(login=c.login, state=c.state, info=c.info, tried=c.tried_at and c.tried_at.astimezone(config.tz).isoformat(timespec="minutes"))


async def of_flat(s, flat_id: int) -> dict:
    return {c.kind: cabinet_out(c) for c in await s.scalars(select(Cabinet).where(Cabinet.flat_id == flat_id))}


class CabinetIn(BaseModel):
    login: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=100)]
    password: Annotated[str, StringConstraints(min_length=1, max_length=200)]


@cabinet_api.put("/{flat_id}/{kind}")
async def put(flat_id: int, kind: Kind, body: CabinetIn, w: Boss, s: S):
    f = await s.get(Flat, flat_id)
    if not f or f.archived:
        raise HTTPException(404, "not_found")
    secret = vault().encrypt(body.password.encode()).decode()
    await s.merge(Cabinet(flat_id=flat_id, kind=kind, login=body.login, secret=secret, state="new", info="", tried_at=None))
    log(s, w.user.tg_id, "cabinet_saved", flat=flat_id, kind=kind)
    await s.commit()
    return {"ok": True}


@cabinet_api.delete("/{flat_id}/{kind}")
async def drop(flat_id: int, kind: Kind, w: Boss, s: S):
    await s.execute(delete(Cabinet).where(Cabinet.flat_id == flat_id, Cabinet.kind == kind))
    log(s, w.user.tg_id, "cabinet_deleted", flat=flat_id, kind=kind)
    await s.commit()
    return {"ok": True}


class NextIn(BaseModel):
    flat_id: int | None = None  # нажали «Обновить» у этой квартиры


@cabinet_api.post("/next")
async def following(body: NextIn, w: Boss, s: S):
    """Один кабинет, который пора обновить. Два телефона не получат один и тот же."""
    if not w.device:
        raise HTTPException(403, "device")
    t = service.now()
    due = or_(Cabinet.tried_at.is_(None),
              Cabinet.tried_at < t - AGAIN if body.flat_id else
              or_(Cabinet.tried_at < t - EVERY, (Cabinet.state == "retry") & (Cabinet.tried_at < t - RETRY)))
    where = [~Flat.archived, Cabinet.state.not_in(STOP), due] + ([Cabinet.flat_id == body.flat_id] if body.flat_id else [])
    row = (await s.execute(select(Cabinet, Flat).join(Flat, Flat.id == Cabinet.flat_id).where(*where)
                           .order_by(Cabinet.tried_at.nulls_first(), Cabinet.flat_id).limit(1).with_for_update(of=Cabinet, skip_locked=True))).first()
    if not row:
        return None
    c, f = row
    try:
        password = vault().decrypt(c.secret).decode()
    except InvalidToken:  # сменился ключ сервера: пароль нужно ввести заново
        c.state, c.info = "login", ""
        await s.commit()
        return None
    c.tried_at, c.state = t, "retry"  # если телефон пропадёт, попробуем через час
    await s.commit()
    return dict(flat_id=f.id, kind=c.kind, account=f.accounts.get(c.kind, ""), login=c.login, password=password)


class ResultIn(BaseModel):
    amount: Annotated[int, Field(ge=-10**12, le=10**12)] | None = None  # минус: долг
    error: Literal["login", "account", "layout", "check", "timeout"] | None = None
    info: Annotated[str, StringConstraints(strip_whitespace=True, max_length=160)] = ""


@cabinet_api.post("/{flat_id}/{kind}/result")
async def result(flat_id: int, kind: Kind, body: ResultIn, w: Boss, s: S):
    if not w.device:
        raise HTTPException(403, "device")
    if (body.amount is None) == (body.error is None):
        raise HTTPException(422, "required")
    c = await s.get(Cabinet, (flat_id, kind))
    f = await s.get(Flat, flat_id)
    if not c or not f:
        raise HTTPException(404, "not_found")
    c.info = body.info
    if body.error:
        c.state = body.error if body.error in STOP else "retry"
        c.info = body.info or body.error
    else:
        c.state = "ok"
        at = service.now().astimezone(config.tz).isoformat(timespec="minutes")
        f.balances = f.balances | {kind: {"amount": body.amount, "at": at}}
    await s.commit()
    return {"ok": True}

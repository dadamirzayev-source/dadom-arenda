"""Приложение на телефон: одноразовый код из бота, вход и отключение устройств."""
import secrets
import time
from collections import deque
from datetime import timedelta
from pathlib import Path
from typing import Annotated

from aiogram.exceptions import TelegramAPIError
from aiogram.types import CopyTextButton, FSInputFile
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, StringConstraints
from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import AsyncSession

from . import notify, service
from .api import Boss, S
from .auth import digest
from .config import config
from .models import Device, LoginCode, User
from .notify import B, kb
from .service import log
from .texts import t

device_api = APIRouter(prefix="/api")
APK = Path(__file__).with_name("arenda.apk")
CODE_LIFE = timedelta(minutes=10)
# Код из 8 цифр живёт 10 минут; с таким пределом подобрать его нельзя
MISSES, WINDOW = 300, 600
_misses: deque[float] = deque()


async def new_code(s: AsyncSession, user: User) -> str:
    code = f"{secrets.randbelow(10**8):08d}"
    await s.merge(LoginCode(user_id=user.id, code=digest(code), until=service.now() + CODE_LIFE))
    await s.commit()
    return code


async def send_code(s: AsyncSession, user: User) -> bool:
    code = await new_code(s, user)
    return await notify.send(user.tg_id, t(user.lang, "app_code", code=f"{code[:4]} {code[4:]}", url=config.app_url.rstrip("/")),
                             kb([B(text=t(user.lang, "app_copy"), copy_text=CopyTextButton(text=code))],
                                [B(text=t(user.lang, "app_new"), callback_data="code")]))


async def send_app(s: AsyncSession, user: User) -> bool:
    """Файл приложения и код к нему."""
    if APK.exists() and notify.bot:
        try:
            await notify.bot.send_document(user.tg_id, FSInputFile(APK, "Dadom-Arenda.apk"), caption=t(user.lang, "app_file"))
        except TelegramAPIError as e:
            notify.log.warning("Приложение не отправлено: %s", e)
    return await send_code(s, user)


class LoginIn(BaseModel):
    code: Annotated[str, StringConstraints(max_length=20)]
    name: Annotated[str, StringConstraints(strip_whitespace=True, max_length=80)] = ""


@device_api.post("/login")
async def login(body: LoginIn, s: S):
    while _misses and time.monotonic() - _misses[0] > WINDOW:
        _misses.popleft()
    if len(_misses) >= MISSES:
        raise HTTPException(429, "many")
    code = "".join(c for c in body.code if c in "0123456789")
    # Удаление и проверка одним действием: два входа по одному коду невозможны
    uid = await s.scalar(delete(LoginCode).where(LoginCode.code == digest(code), LoginCode.until > service.now())
                         .returning(LoginCode.user_id))
    user = await s.get(User, uid) if uid else None
    if not user or user.tg_id not in config.staff:
        await s.rollback()
        _misses.append(time.monotonic())
        raise HTTPException(403, "code")
    token = secrets.token_urlsafe(32)
    d = Device(user_id=user.id, token=digest(token), name=body.name or "?", created_at=service.now(), seen_at=service.now())
    s.add(d)
    await s.flush()
    log(s, user.tg_id, "device_in", device=d.id, name=d.name)
    await s.commit()
    await notify.send(user.tg_id, t(user.lang, "app_in", name=d.name), kb([B(text=t(user.lang, "app_off"), callback_data=f"off:{d.id}")]))
    return {"token": token}


async def turn_off(s: AsyncSession, user: User, device_id: int) -> None:
    """Каждый отключает только свои устройства."""
    if await s.scalar(delete(Device).where(Device.id == device_id, Device.user_id == user.id).returning(Device.id)):
        log(s, user.tg_id, "device_off", device=device_id)
    await s.commit()


@device_api.get("/devices")
async def devices(w: Boss, s: S):
    rows = await s.scalars(select(Device).where(Device.user_id == w.user.id).order_by(Device.seen_at.desc()))
    return [dict(id=d.id, name=d.name, seen=d.seen_at.astimezone(config.tz).date(), current=d.id == w.device) for d in rows]


@device_api.delete("/devices/{device_id}")
async def device_off(device_id: int, w: Boss, s: S):
    await turn_off(s, w.user, device_id)
    return {"ok": True}


@device_api.post("/devices/invite")
async def device_invite(w: Boss, s: S):
    if not await send_app(s, w.user):
        raise HTTPException(503, "telegram")
    return {"ok": True}

import hashlib
import hmac
import json
import time
from dataclasses import dataclass
from datetime import timedelta
from urllib.parse import parse_qsl

from fastapi import Depends, Header, HTTPException
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from . import service
from .config import config
from .db import get_session
from .models import Device, User
from .service import get_user


def check_init_data(raw: str, token: str, ttl: int) -> dict:
    """Подпись Telegram доказывает, кто открыл приложение. Подделать её без токена нельзя."""
    data = dict(parse_qsl(raw, keep_blank_values=True))
    got = data.pop("hash", "")
    check = "\n".join(f"{k}={v}" for k, v in sorted(data.items()))
    secret = hmac.new(b"WebAppData", token.encode(), hashlib.sha256).digest()
    want = hmac.new(secret, check.encode(), hashlib.sha256).hexdigest()
    if not hmac.compare_digest(want, got):
        raise ValueError("bad signature")
    if time.time() - int(data.get("auth_date", 0)) > ttl:
        raise ValueError("expired")
    return json.loads(data["user"])


IDLE = timedelta(days=180)  # телефон, который столько не открывали, входит заново


def digest(secret: str) -> str:
    """В базе и её копиях лежит отпечаток: войти с ним нельзя."""
    return hmac.new(config.bot_token.encode(), secret.encode(), hashlib.sha256).hexdigest()


@dataclass
class Who:
    user: User
    staff: bool
    device: int | None = None  # вход по коду, а не через Telegram


async def by_device(s: AsyncSession, token: str) -> Who:
    d = await s.scalar(select(Device).where(Device.token == digest(token)))
    user = await s.get(User, d.user_id) if d else None
    # Убрали человека из настроек сервера: его телефоны перестают входить сразу
    if not user or user.tg_id not in config.staff or service.now() - d.seen_at > IDLE:
        raise HTTPException(401, "auth")
    if service.now() - d.seen_at > timedelta(hours=1):
        d.seen_at = service.now()
        await s.commit()
    return Who(user, True, d.id)


async def who(authorization: str = Header(""), s: AsyncSession = Depends(get_session)) -> Who:
    if authorization.startswith("app "):
        return await by_device(s, authorization.removeprefix("app "))
    try:
        tg = check_init_data(authorization.removeprefix("tma "), config.bot_token, config.init_data_ttl)
    except (ValueError, KeyError):
        raise HTTPException(401, "auth")
    name = " ".join(filter(None, [tg.get("first_name"), tg.get("last_name")]))
    user = await get_user(s, tg["id"], name, tg.get("language_code"))
    await s.commit()
    return Who(user, tg["id"] in config.staff)


async def staff(w: Who = Depends(who)) -> Who:
    if not w.staff:
        raise HTTPException(403, "forbidden")
    return w

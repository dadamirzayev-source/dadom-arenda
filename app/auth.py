import hashlib
import hmac
import json
import time
from dataclasses import dataclass
from urllib.parse import parse_qsl

from fastapi import Depends, Header, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession

from .config import config
from .db import get_session
from .models import User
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


@dataclass
class Who:
    user: User
    staff: bool


async def who(authorization: str = Header(""), s: AsyncSession = Depends(get_session)) -> Who:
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

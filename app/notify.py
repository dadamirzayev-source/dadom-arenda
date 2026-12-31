"""Отправка сообщений. Ошибка Telegram никогда не ломает запись в базу."""
import logging
import time
from html import escape

from aiogram import Bot
from aiogram.exceptions import TelegramAPIError, TelegramBadRequest, TelegramForbiddenError
from aiogram.types import InlineKeyboardButton as B
from aiogram.types import InlineKeyboardMarkup, WebAppInfo

from .config import config
from .models import Lease, Payment, User
from .texts import money, t

log = logging.getLogger("arenda")
bot: Bot | None = None
_last_alert = 0.0


def kb(*rows) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(inline_keyboard=[list(r) for r in rows if r])


def app_button(lang: str, path: str = "", label: str = "open") -> B:
    return B(text=t(lang, label), web_app=WebAppInfo(url=config.app_url.rstrip("/") + "/" + path))


async def send(tg_id: int, text: str, markup=None) -> bool:
    """True: доставлено или доставить нельзя в принципе. False: стоит повторить позже."""
    if bot is None:
        return False
    try:
        await bot.send_message(tg_id, text, reply_markup=markup)
        return True
    except (TelegramForbiddenError, TelegramBadRequest) as e:
        log.warning("Не доставлено %s: %s", tg_id, e)
        return True
    except TelegramAPIError as e:
        log.warning("Повторим позже %s: %s", tg_id, e)
        return False


async def username() -> str:
    """Имя бота для ссылки. Если Telegram недоступен, приложение всё равно откроется."""
    try:
        return (await bot.me()).username or "" if bot else ""
    except TelegramAPIError:
        return ""


async def alert(text: str) -> None:
    """Сообщение программисту, не чаще раза в 10 минут."""
    global _last_alert
    if not config.admin_id or (_last_alert and time.monotonic() - _last_alert < 600):
        return
    _last_alert = time.monotonic()
    await send(config.admin_id, "Ошибка в программе: " + escape(text[:1500], quote=False))


async def claim_to_owner(p: Payment, lease: Lease, lang: str) -> None:
    await send(config.owner_id,
               t(lang, "claim", name=lease.tenant_name, sum=money(p.amount, lease.currency, lang), flat=lease.flat.title),
               kb([B(text=t(lang, "claim_yes"), callback_data=f"ok:{p.id}")],
                  [app_button(lang, f"?open=claim/{p.id}", "claim_part"),
                   B(text=t(lang, "claim_no"), callback_data=f"no:{p.id}")]))


async def paid_to_tenant(tenant: User | None, lease: Lease, amount: int, debt: int) -> None:
    if not tenant:
        return
    text = t(tenant.lang, "paid", sum=money(amount, lease.currency, tenant.lang))
    if debt:
        text += "\n" + t(tenant.lang, "still_debt", sum=money(debt, lease.currency, tenant.lang))
    await send(tenant.tg_id, text)


async def linked(lease: Lease, lang_owner: str, next_line: str = "") -> None:
    """Арендатор подключился: пишем ему и отцу."""
    u = lease.tenant
    text = t(u.lang, "linked", flat=lease.flat.title) + ("\n" + next_line if next_line else "")
    await send(u.tg_id, text, kb([app_button(u.lang)]))
    await send(config.owner_id, t(lang_owner, "owner_linked", name=lease.tenant_name, flat=lease.flat.title))

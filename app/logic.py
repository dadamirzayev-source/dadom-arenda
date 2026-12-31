"""Расчёты без базы и Telegram: даты оплат, долги, валюта, телефон."""
import re
from calendar import monthrange
from dataclasses import dataclass
from datetime import date, datetime, timedelta

# До 10 000 включительно это доллары, больше это сумы
USD_LIMIT = 10_000


def guess_currency(price: int) -> str:
    return "USD" if price <= USD_LIMIT else "UZS"


def normalize_phone(raw: str) -> str:
    """Оставляет цифры; к 9 цифрам добавляет код Узбекистана."""
    digits = re.sub(r"\D", "", raw or "")
    return "998" + digits if len(digits) == 9 else digits


def due_on(year: int, month: int, day: int) -> date:
    """31 число в коротком месяце превращается в последний день."""
    return date(year, month, min(day, monthrange(year, month)[1]))


def iter_due(start: date, pay_day: int):
    """Дни оплаты начиная со start, без конца."""
    y, m = start.year, start.month
    while True:
        d = due_on(y, m, pay_day)
        if d >= start:
            yield d
        y, m = (y + 1, 1) if m == 12 else (y, m + 1)


def dues_until(start: date, pay_day: int, until: date) -> list[date]:
    out = []
    for d in iter_due(start, pay_day):
        if d > until:
            return out
        out.append(d)


def next_time(at: datetime, repeat: str, day: int, after: datetime) -> datetime:
    """Следующее срабатывание строго позже after."""
    while at <= after:
        if repeat == "week":
            at += timedelta(days=7)
        elif repeat == "month":
            y, m = (at.year + 1, 1) if at.month == 12 else (at.year, at.month + 1)
            at = datetime.combine(due_on(y, m, day), at.timetz())
        else:
            at = datetime.combine(due_on(at.year + 1, at.month, day), at.timetz())
    return at


def month_back(d: date, n: int) -> date:
    """Первое число месяца, который был n месяцев назад."""
    k = d.year * 12 + d.month - 1 - n
    return date(k // 12, k % 12 + 1, 1)


@dataclass
class Balance:
    debt: int                 # сколько должен на сегодня
    overdue_since: date | None  # самый ранний неоплаченный день
    overdue_days: int         # 0, если срок сегодня или долга нет
    next_due: date | None     # ближайшая будущая оплата
    next_amount: int


def balance(charges: list[tuple[date, int]], paid: int, today: date, price: int,
            bill_from: date, pay_day: int, end: date | None, active: bool = True) -> Balance:
    """Деньги гасят сначала самые старые начисления, лишнее идёт вперёд."""
    left = paid
    debt, since = 0, None
    for due, amount in sorted(charges):
        used = min(left, amount)
        left -= used
        if amount > used:
            debt += amount - used
            since = since or due
    days = max((today - since).days, 0) if since else 0

    next_due, next_amount = None, 0
    if active and price > 0:
        last = max((d for d, _ in charges), default=None)
        start = max(bill_from, today + timedelta(days=1), (last + timedelta(days=1)) if last else bill_from)
        for d in iter_due(start, pay_day):
            if end and d > end:
                break
            if left >= price:  # этот месяц оплачен заранее
                left -= price
                continue
            next_due, next_amount = d, price - left
            break
    return Balance(debt, since, days, next_due, next_amount)

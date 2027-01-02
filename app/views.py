"""Как записи, долги и напоминания выглядят для приложения."""
from .config import config
from .models import Loan, Reminder
from .service import loan_left


def loan_out(x: Loan, full: bool = False) -> dict:
    out = dict(id=x.id, side=x.side, person=x.person, amount=x.amount, currency=x.currency, on=x.on, due=x.due,
               left=loan_left(x))
    if full:
        out |= dict(note=x.note, returns=[dict(id=r.id, amount=r.amount, on=r.on) for r in reversed(x.returns) if not r.cancelled])
    return out


def reminder_out(r: Reminder) -> dict:
    at = r.at.astimezone(config.tz)
    return dict(id=r.id, text=r.text, date=at.date(), time=f"{at:%H:%M}", repeat=r.repeat, sent=r.sent,
                flat_id=r.flat_id, flat=r.flat.title if r.flat else None)

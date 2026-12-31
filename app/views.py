"""Как записи, долги и напоминания выглядят для приложения."""
from sqlalchemy import select
from sqlalchemy.orm import selectinload

from .config import config
from .models import Entry, Loan, Reminder
from .service import loan_left


def entry_out(e: Entry) -> dict:
    return dict(id=e.id, kind=e.kind, amount=e.amount, currency=e.currency, on=e.on, category=e.category, note=e.note,
                flat_id=e.flat_id, flat=e.flat.title if e.flat else None)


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


async def entries(s, *where) -> list[Entry]:
    return list((await s.scalars(select(Entry).where(~Entry.cancelled, *where).options(selectinload(Entry.flat))
                                 .order_by(Entry.on.desc(), Entry.id.desc()))).all())

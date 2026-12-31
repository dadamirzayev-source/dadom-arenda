from datetime import date as D

from app.logic import balance, dues_until, guess_currency, normalize_phone
from app.texts import days, money


def test_currency():
    assert [guess_currency(n) for n in (450, 1200, 10_000, 10_001, 4_500_000)] == ["USD", "USD", "USD", "UZS", "UZS"]


def test_phone():
    assert normalize_phone("90 555-01-42") == normalize_phone("+998 (90) 555 01 42") == "998905550142"


def test_dues_short_month():
    assert dues_until(D(2027, 1, 31), 31, D(2027, 4, 30)) == [D(2027, 1, 31), D(2027, 2, 28), D(2027, 3, 31), D(2027, 4, 30)]


def bal(charges, paid, today, price=100, end=None):
    return balance(charges, paid, today, price, D(2027, 1, 5), 5, end)


def test_no_debt_before_first_day():
    b = bal([], 0, D(2027, 1, 1))
    assert (b.debt, b.next_due, b.next_amount) == (0, D(2027, 1, 5), 100)


def test_partial_pays_oldest_first():
    b = bal([(D(2027, 1, 5), 100), (D(2027, 2, 5), 100)], 130, D(2027, 2, 10))
    assert (b.debt, b.overdue_since, b.overdue_days, b.next_due) == (70, D(2027, 2, 5), 5, D(2027, 3, 5))


def test_due_today_is_not_overdue():
    b = bal([(D(2027, 1, 5), 100)], 0, D(2027, 1, 5))
    assert (b.debt, b.overdue_days, b.next_due) == (100, 0, D(2027, 2, 5))


def test_prepaid_months_are_skipped():
    b = bal([(D(2027, 1, 5), 100)], 250, D(2027, 1, 6))
    assert (b.debt, b.next_due, b.next_amount) == (0, D(2027, 3, 5), 50)


def test_no_next_payment_after_end():
    assert bal([(D(2027, 1, 5), 100)], 100, D(2027, 1, 6), end=D(2027, 2, 4)).next_due is None


def test_words():
    assert [days(n, "ru") for n in (1, 3, 5, 11, 21, 22)] == ["1 день", "3 дня", "5 дней", "11 дней", "21 день", "22 дня"]
    assert money(4_500_000, "UZS", "ru") == "4\u00a0500\u00a0000\u00a0сум"

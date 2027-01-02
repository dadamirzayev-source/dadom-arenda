from datetime import datetime

from app.config import config
from app.logic import next_time
from tests.conftest import AZIZ, OWNER
from tests.test_app import tick


def T(text):
    return datetime.fromisoformat(text).replace(tzinfo=config.tz)


def test_repeat_keeps_original_day():
    a = next_time(T("2027-01-31 09:00"), "month", 31, T("2027-01-31 09:00"))
    b = next_time(a, "month", 31, a)
    assert [a.date().isoformat(), b.date().isoformat(), a.hour] == ["2027-02-28", "2027-03-31", 9]
    assert next_time(T("2027-01-04 09:00"), "week", 4, T("2027-01-20 09:00")) == T("2027-01-25 09:00")
    assert next_time(T("2028-02-29 09:00"), "year", 29, T("2028-02-29 09:00")) == T("2029-02-28 09:00")


async def test_tenant_has_no_access(api, make, join):
    await make()
    await join(AZIZ)
    for method, path in (("GET", "/ledger"), ("GET", "/loans"), ("GET", "/report"), ("POST", "/reminders"), ("DELETE", "/loans/1")):
        await api(AZIZ, method, path, 403, **({"json": {}} if method == "POST" else {}))


async def test_rent_list_and_report(api, make, clock):
    x = await make()
    clock.set("2027-01-20 12:00")
    await api(OWNER, "POST", f"/leases/{x['id']}/payments", 201, json={"amount": 4_500_000, "paid_on": "2027-01-05"})
    await api(OWNER, "POST", f"/leases/{x['id']}/payments", 201, json={"amount": 300_000, "paid_on": "2026-12-15"})
    r = await api(OWNER, "GET", "/report")
    assert r["in"] == {"UZS": 4_500_000, "USD": 0} and r["flats"] == [{"flat": "Чиланзар", "in": {"UZS": 4_500_000, "USD": 0}}]
    assert [m["month"] for m in r["months"]] == ["2026-08", "2026-09", "2026-10", "2026-11", "2026-12", "2027-01"]
    assert r["months"][4]["in"]["UZS"] == 300_000 and r["deposits"]["UZS"] == 4_500_000
    assert (await api(OWNER, "GET", "/report?month=2026-12"))["in"]["UZS"] == 300_000
    await api(OWNER, "GET", "/report?month=2026-13", 422)
    led = await api(OWNER, "GET", "/ledger")
    assert [p["amount"] for p in led] == [4_500_000, 300_000] and led[0]["name"] == "Азиз"


async def test_loans(api):
    a = await api(OWNER, "POST", "/loans", 201, json=dict(side="lent", person="Рустам", amount=6_000_000, due="2027-01-20"))
    await api(OWNER, "POST", "/loans", 201, json=dict(side="borrowed", person="Анвар", amount=300))
    await api(OWNER, "POST", "/loans", 422, json=dict(side="lent", person="Х", amount=5, due="2026-01-01"))
    x = await api(OWNER, "POST", f"/loans/{a['id']}/returns", 201, json={"amount": 2_000_000})
    assert x["left"] == 4_000_000
    await api(OWNER, "POST", f"/loans/{a['id']}/returns", 422, json={"amount": 4_000_001})
    x = await api(OWNER, "DELETE", f"/loans/{a['id']}/returns/{x['returns'][0]['id']}")
    assert x["left"] == 6_000_000 and x["returns"] == []
    r = await api(OWNER, "GET", "/report")
    assert r["lent"]["UZS"] == 6_000_000 and r["borrowed"]["USD"] == 300
    assert len((await api(OWNER, "GET", "/home"))["loans"]) == 2
    await api(OWNER, "POST", f"/loans/{a['id']}/returns", 201, json={"amount": 6_000_000})
    assert len((await api(OWNER, "GET", "/home"))["loans"]) == 1


def rem(**kw):
    return dict(text="Вызвать <сантехника>", date="2027-01-02", time="10:00") | kw


async def test_reminder_once_and_buttons(api, tg, clock, make):
    x = await make()
    await api(OWNER, "POST", "/reminders", 422, json=rem(date="2026-12-31"))
    r = await api(OWNER, "POST", "/reminders", 201, json=rem(flat_id=x["flat_id"]))
    await tick(clock, "2027-01-02 09:59")
    assert not any("сантехника" in m and "Сводка" not in m for m in tg.texts(OWNER))
    await tick(clock, "2027-01-02 10:00")
    await tick(clock, "2027-01-02 10:01")
    got = [m for m in tg.texts(OWNER) if m.startswith("<b>Вызвать &lt;сантехника&gt;</b>")]
    assert len(got) == 1 and "Чиланзар" in got[0]
    await tg.press(AZIZ, f"r_done:{r['id']}")  # чужой не может закрыть
    assert (await api(OWNER, "GET", "/home"))["reminders"][0]["sent"]
    await tg.press(OWNER, f"r_hour:{r['id']}")
    assert "2 января, 11:01" in tg.texts(OWNER)[-1]
    await tick(clock, "2027-01-02 11:01")
    assert tg.texts(OWNER)[-1].startswith("<b>Вызвать")
    await tg.press(OWNER, f"r_done:{r['id']}")
    assert (await api(OWNER, "GET", "/home"))["reminders"] == []
    await tg.press(OWNER, f"r_day:{r['id']}")
    assert "уже закрыто" in tg.texts(OWNER)[-1]


async def test_repeating_reminder(api, sent, clock):
    await api(OWNER, "POST", "/reminders", 201, json=rem(date="2027-01-31", repeat="month"))
    await tick(clock, "2027-01-31 10:05")
    r = (await api(OWNER, "GET", "/home"))["reminders"][0]
    assert r["date"] == "2027-02-28" and not r["sent"]
    # Сервер был выключен несколько месяцев: одно сообщение, а не пачка
    n = len(sent)
    await tick(clock, "2027-06-15 08:00")
    assert len(sent) == n + 1
    assert (await api(OWNER, "GET", "/home"))["reminders"][0]["date"] == "2027-06-30"


async def test_digest_has_tasks_and_loans(api, sent, clock):
    await api(OWNER, "POST", "/reminders", 201, json=rem())
    await api(OWNER, "POST", "/loans", 201, json=dict(side="lent", person="Рустам", amount=6_000_000, due="2027-01-04"))
    await api(OWNER, "POST", "/loans", 201, json=dict(side="borrowed", person="Анвар", amount=300, due="2027-01-30"))
    await tick(clock, "2027-01-02 09:00")
    text = sent[-1][1].replace("\u00a0", " ")
    assert "Вызвать &lt;сантехника&gt;, 10:00" in text and "Рустам должен вернуть 6 000 000 сум 4 января" in text and "Анвар" not in text

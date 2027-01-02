import io
import time

from PIL import Image

from app import jobs, photos
from tests.conftest import ADMIN, AZIZ, OWNER, STRANGER, sign


async def tick(clock, at):
    clock.set(at)
    await jobs.tick()


async def test_forged_or_old_login_refused(api):
    for raw in ("", sign(OWNER, token="1:WRONG"), sign(OWNER, at=time.time() - 90_000), sign(OWNER).replace("1001", "1002")):
        r = await api.raw.get("/api/flats", headers={"Authorization": "tma " + raw})
        assert r.status_code == 401


async def test_tenant_cannot_open_owner_pages(api, make, join):
    x = await make()
    await join(AZIZ)
    for path in ("/home", "/flats", f"/flats/{x['flat_id']}", "/payments", "/settings"):
        await api(AZIZ, "GET", path, 403)
    await api(AZIZ, "POST", f"/leases/{x['id']}/end", 403, json={"returned": 0})
    await api(ADMIN, "GET", "/home")


async def test_tenant_sees_only_own_and_no_private_fields(api, make, join, sent):
    x = await make(note="секрет")
    assert (await api(AZIZ, "GET", "/tenant"))["leases"] == []
    await join(AZIZ)
    view = (await api(AZIZ, "GET", "/tenant"))["leases"][0]
    assert view["accounts"] == {"gas": "555"} and view["next_due"] == "2027-01-05"
    assert not {"note", "cadastre", "price", "deposit", "start", "end", "cabinets"} & view.keys() and view["balances"] == {}
    assert (await api(STRANGER, "GET", "/tenant"))["leases"] == []
    await api(STRANGER, "POST", f"/tenant/{x['id']}/claim", 404, json={})
    assert any(i == OWNER and "подключился" in m for i, m, _ in sent)


async def test_wrong_phone_not_linked(api, make, join):
    await make()
    assert not await join(STRANGER, "998901112233")
    assert (await api(STRANGER, "GET", "/tenant"))["leases"] == []


async def test_currency_auto_and_manual(make):
    assert (await make("А", price=1200))["currency"] == "USD"
    assert (await make("Б", price=3_000_000))["currency"] == "UZS"
    assert (await make("В", price=9000, currency="UZS"))["currency"] == "UZS"


async def test_flat_cannot_be_rented_twice(api, make):
    x = await make()
    await api(OWNER, "POST", f"/flats/{x['flat_id']}/lease", 409, json=dict(
        tenant_name="Б", tenant_phone="901112233", start="2027-01-05", pay_day=5, price=500))
    await api(OWNER, "DELETE", f"/flats/{x['flat_id']}", 409)


async def test_old_tenant_starts_without_debt(make):
    x = await make(start="2025-03-05")
    assert x["debt"] == 0 and x["next_due"] == "2027-01-05"


async def test_claim_partial_then_rest(api, make, join, clock, sent):
    x = await make()
    await join(AZIZ)
    clock.set("2027-01-05 12:00")
    await api(AZIZ, "POST", f"/tenant/{x['id']}/claim", 201, json={})
    await api(AZIZ, "POST", f"/tenant/{x['id']}/claim", 409, json={})  # второй раз нельзя
    claim = (await api(OWNER, "GET", "/payments"))[0]
    assert claim["status"] == "claimed" and claim["amount"] == 4_500_000
    await api(OWNER, "POST", f"/payments/{claim['id']}/confirm", json={"amount": 2_000_000})
    await api(OWNER, "POST", f"/payments/{claim['id']}/confirm", 409, json={})
    home = await api(OWNER, "GET", "/home")
    assert home["debt"]["UZS"] == 2_500_000
    assert "не полностью" in sent[-1][1] and sent[-1][0] == AZIZ
    await api(OWNER, "POST", f"/leases/{x['id']}/payments", 201, json={"amount": 2_500_000})
    view = (await api(AZIZ, "GET", "/tenant"))["leases"][0]
    assert view["debt"] == 0 and view["next_due"] == "2027-02-05"


async def test_cancelled_payment_returns_debt(api, make, clock):
    x = await make()
    clock.set("2027-01-06 12:00")
    await api(OWNER, "POST", f"/leases/{x['id']}/payments", 201, json={"amount": 4_500_000})
    pid = (await api(OWNER, "GET", "/payments"))[0]["id"]
    await api(OWNER, "DELETE", f"/payments/{pid}")
    assert (await api(OWNER, "GET", "/home"))["debt"]["UZS"] == 4_500_000


async def test_end_disconnects_and_next_tenant_connects(api, make, join, clock, sent):
    x = await make()
    await join(AZIZ)
    clock.set("2027-01-06 12:00")
    await api(OWNER, "POST", f"/leases/{x['id']}/end", 422, json={"returned": 9_000_000})
    await api(OWNER, "POST", f"/leases/{x['id']}/end", json={"returned": 3_500_000})
    assert (await api(AZIZ, "GET", "/tenant")) == {"leases": [], "owner_phone": ""}
    await api(AZIZ, "POST", f"/tenant/{x['id']}/message", 404, json={"text": "?"})
    assert "отключена" in sent[-1][1]
    # Удержанный залог закрыл часть долга, остальное видно в должниках
    home = await api(OWNER, "GET", "/home")
    assert home["debt"]["UZS"] == 3_500_000 and home["leases"][0]["status"] == "ended"
    await api(OWNER, "POST", f"/flats/{x['flat_id']}/lease", 201, json=dict(
        tenant_name="Новый", tenant_phone="901112233", start="2027-01-07", pay_day=7, price=500))
    await join(STRANGER, "998901112233")
    assert len((await api(STRANGER, "GET", "/tenant"))["leases"]) == 1
    assert len((await api(OWNER, "GET", f"/flats/{x['flat_id']}"))["history"]) == 1


def edit(x, **kw):
    keys = "tenant_name tenant_phone end pay_day price deposit".split()
    return {k: x[k] for k in keys} | kw


async def test_renew_keeps_old_price_for_past(api, make, clock, join, sent):
    x = await make(end="2027-02-28")
    await join(AZIZ)
    clock.set("2027-02-10 12:00")
    y = await api(OWNER, "PATCH", f"/leases/{x['id']}", json=edit(x, end="2028-02-28", price=5_000_000))
    assert y["debt"] == 9_000_000 and y["next_amount"] == 5_000_000
    assert "обновлён" in sent[-1][1]


async def test_new_pay_day_does_not_charge_month_twice(api, make, clock):
    x = await make()
    clock.set("2027-01-10 12:00")
    y = await api(OWNER, "PATCH", f"/leases/{x['id']}", json=edit(x, pay_day=20))
    assert y["next_due"] == "2027-02-20" and y["debt"] == 4_500_000
    clock.set("2027-02-21 12:00")
    assert (await api(OWNER, "GET", "/home"))["debt"]["UZS"] == 9_000_000


async def test_phone_change_disconnects_old_person(api, make, join):
    x = await make()
    await join(AZIZ)
    y = await api(OWNER, "PATCH", f"/leases/{x['id']}", json=edit(x, tenant_phone="901112233"))
    assert not y["connected"] and not (await api(AZIZ, "GET", "/tenant"))["leases"]


async def test_meters_photo_or_number(api, make, join):
    x = await make()
    await join(AZIZ)
    buf = io.BytesIO()
    Image.new("RGB", (3000, 2000), "gray").save(buf, "PNG")
    url = f"/leases/{x['id']}/meters"
    a = await api(OWNER, "POST", url, 201, data={"kind": "water"}, files={"photo": ("a.png", buf.getvalue())})
    b = await api(OWNER, "POST", url, 201, data={"kind": "electricity", "value": "01542"})
    assert a["photo"] and b["value"] == "01542"
    await api(OWNER, "POST", url, 422, data={"kind": "gas"})
    await api(OWNER, "POST", url, 422, data={"kind": "gas"}, files={"photo": ("a.jpg", b"not a photo")})
    raw = await api(AZIZ, "GET", f"/photos/{a['id']}")
    assert max(Image.open(io.BytesIO(raw)).size) == 1800
    await api(STRANGER, "GET", f"/photos/{a['id']}", 404)
    await api(OWNER, "DELETE", f"/meters/{a['id']}")
    await api(OWNER, "GET", f"/photos/{a['id']}", 404)


async def test_tenant_reminders(api, make, join, clock, sent):
    await make()
    await join(AZIZ)
    def got(): return [m for i, m, _ in sent if i == AZIZ]
    sent.clear()
    await tick(clock, "2027-01-02 09:59")
    assert not got()
    await tick(clock, "2027-01-02 10:00")
    await tick(clock, "2027-01-02 10:01")  # повторно не шлём
    assert len(got()) == 1 and "Через 3 дня" in got()[0]
    await tick(clock, "2027-01-03 10:00")
    assert len(got()) == 1
    await tick(clock, "2027-01-05 18:00")  # сервер включился поздно
    assert "Сегодня день оплаты" in got()[-1]
    await tick(clock, "2027-01-08 10:00")
    assert "просрочка 3 дня" in got()[-1]


async def test_uzbek_and_own_remind_days(api, make, join, clock, sent):
    await make()
    await join(AZIZ)
    await api(AZIZ, "PATCH", "/me", json={"lang": "uz", "remind_days": 1})
    await tick(clock, "2027-01-02 10:00")
    n = len(sent)
    await tick(clock, "2027-01-04 10:00")
    mine = [m for i, m, _ in sent[n:] if i == AZIZ]
    assert len(mine) == 1 and "1 kun" in mine[0] and "5-yanvar" in mine[0]


async def test_contract_reminder(api, make, join, clock, sent):
    await make(end="2027-02-09")
    await join(AZIZ)
    await tick(clock, "2027-01-10 10:00")
    assert any("заканчивается 9 февраля, осталось 30 дней" in m for i, m, _ in sent if i == AZIZ)


async def test_digest(api, make, clock, sent):
    await tick(clock, "2027-01-01 09:00")
    assert "спокойно" in sent[-1][1]
    await make("Чиланзар")
    await make("Юнусабад", tenant_name="Дил <b>", tenant_phone="901112233", price=450, pay_day=10, start="2027-01-10", end="2027-01-31")
    await api(OWNER, "POST", "/flats", 201, json={"title": "Сергели"})
    n = len(sent)
    await tick(clock, "2027-01-08 09:00")
    await tick(clock, "2027-01-08 09:05")
    assert len(sent) == n + 1
    text = sent[-1][1].replace("\u00a0", " ")
    print(text)
    for part in ("Сводка на 8 января", "Просрочка", "Азиз, Чиланзар: <b>4 500 000 сум</b>, 3 дня", "10 января, Дил &lt;b&gt;, Юнусабад: <b>450 $</b>",
                 "до 31 января, осталось 23 дня", "• Сергели", "Всего вам должны"):
        assert part in text, part


async def test_digest_sections_can_be_off(api, make, clock, sent):
    await make()
    cfg = await api(OWNER, "GET", "/settings")
    cfg["sections"]["overdue"] = False
    cfg["digest_time"] = "07:30"
    await api(OWNER, "PUT", "/settings", json=cfg)
    await tick(clock, "2027-01-08 07:30")
    assert "Просрочка" not in sent[-1][1] and "Всего вам должны" in sent[-1][1]
    await api(OWNER, "PUT", "/settings", 422, json=cfg | {"digest_time": "25:00"})


async def test_flat_photo(api):
    f = await api(OWNER, "POST", "/flats", 201, json={"title": "7-35"})
    buf = io.BytesIO()
    Image.new("RGB", (2000, 1500), "tan").save(buf, "JPEG")
    url = f"/flats/{f['id']}/photo"
    first = (await api(OWNER, "POST", url, files={"photo": ("a.jpg", buf.getvalue())}))["photo"]
    second = (await api(OWNER, "POST", url, files={"photo": ("a.jpg", buf.getvalue())}))["photo"]
    assert first != second and len(list(photos.FOLDER.glob(first))) == 0
    assert Image.open(io.BytesIO(await api(OWNER, "GET", url))).size == (1000, 750)
    await api(AZIZ, "GET", url, 403)
    await api(OWNER, "POST", url, 422, files={"photo": ("a.jpg", b"text")})
    assert (await api(OWNER, "PUT", f"/flats/{f['id']}", json={"title": "7-36"}))["photo"] == second
    assert (await api(OWNER, "DELETE", url))["photo"] is None
    await api(OWNER, "GET", url, 404)


async def test_sdh_account(api):
    f = await api(OWNER, "POST", "/flats", 201, json={"title": "А", "accounts": {"sdh": "777", "hot_water": "5"}})
    assert f["accounts"] == {"sdh": "777", "hot_water": "5"}


async def test_text_size(api):
    assert (await api(OWNER, "GET", "/me"))["text_size"] == 2  # отцу сразу крупно
    assert (await api(ADMIN, "GET", "/me"))["text_size"] == 1
    assert (await api(OWNER, "PATCH", "/me", json={"text_size": 3}))["text_size"] == 3
    assert (await api(OWNER, "PATCH", "/me", json={"lang": "uz"}))["text_size"] == 3
    await api(OWNER, "PATCH", "/me", 422, json={"text_size": 9})


async def test_rent_with_empty_fields(tg, api, clock):
    f = await api(OWNER, "POST", "/flats", 201, json={"title": "А"})
    url = f"/flats/{f['id']}/lease"
    await api(OWNER, "POST", url, 422, json={"tenant_phone": "+998 90 12"})  # недописанный номер
    x = await api(OWNER, "POST", url, 201, json={"tenant_phone": "+998 "})
    assert (x["tenant_name"], x["tenant_phone"], x["price"], x["pay_day"], x["start"], x["end"]) == ("Без имени", "", 0, 1, "2027-01-01", None)
    assert x["debt"] == 0 and x["next_due"] is None
    clock.set("2027-03-10 12:00")
    assert (await api(OWNER, "GET", "/home"))["leases"][0]["debt"] == 0
    await api(OWNER, "GET", "/report")
    from app.db import Session
    from app.jobs import digest
    async with Session() as s:
        assert "Без имени" not in await digest(s, "ru", {})
    # Дописали цену в марте: долг только за март, валюту можно выбрать
    x = await api(OWNER, "PATCH", f"/leases/{x['id']}", json={"tenant_name": "Азиз", "tenant_phone": "901234567", "price": 3_000_000, "currency": "UZS"})
    assert (x["debt"], x["currency"], x["next_due"]) == (3_000_000, "UZS", "2027-04-01")
    x = await api(OWNER, "PATCH", f"/leases/{x['id']}", json={"tenant_name": "Азиз", "tenant_phone": "901234567", "price": 3_000_000, "currency": "USD"})
    assert x["currency"] == "UZS"


async def test_document_two_sides(tg, api, clock, monkeypatch):
    from app import vault
    f = await api(OWNER, "POST", "/flats", 201, json={"title": "А"})
    x = await api(OWNER, "POST", f"/flats/{f['id']}/lease", 201, json={})
    assert x["document"] == {"front": False, "back": False}
    buf = io.BytesIO()
    Image.new("RGB", (3000, 2000), "tan").save(buf, "JPEG")
    url = f"/leases/{x['id']}/document/"
    shot = {"photo": ("a.jpg", buf.getvalue())}
    before = set(photos.FOLDER.glob("*.enc"))
    await api(OWNER, "PUT", url + "front", files=shot)
    await api(OWNER, "PUT", url + "front", files=shot)  # замена не оставляет старый файл
    await api(OWNER, "PUT", url + "back", files=shot)
    files = set(photos.FOLDER.glob("*.enc")) - before
    assert len(files) == 2 and not any(p.read_bytes().startswith(b"\xff\xd8") for p in files)
    assert Image.open(io.BytesIO(await api(OWNER, "GET", url + "front"))).size == (2000, 1333)
    await api(AZIZ, "GET", url + "front", 403)
    await api(OWNER, "PUT", url + "front", 422, files={"photo": ("a.jpg", b"text")})
    await api(OWNER, "PUT", url + "left", 422, files=shot)
    await api(OWNER, "POST", f"/leases/{x['id']}/end", json={"returned": 0})
    await api(OWNER, "DELETE", url + "back")
    h = (await api(OWNER, "GET", f"/flats/{f['id']}"))["history"][0]
    assert h["document"] == {"front": True, "back": False}
    await api(OWNER, "GET", url + "back", 404)
    monkeypatch.setattr(vault.config, "vault_key", "")
    await api(OWNER, "GET", url + "front", 503)


async def test_tenant_sees_dates_not_sums(api, make, join, clock, sent):
    x = await make()
    await join(AZIZ)
    for at in ("2027-01-02 10:00", "2027-01-05 10:00", "2027-01-08 10:00"):
        await tick(clock, at)
    await api(OWNER, "POST", f"/leases/{x['id']}/payments", 201, json={"amount": 1_000_000})
    mine = [m.replace("\u00a0", " ") for i, m, _ in sent if i == AZIZ]
    assert any("5 января" in m for m in mine) and any("Сегодня день оплаты" in m for m in mine) and any("просрочка 3 дня" in m for m in mine)
    assert not any("000" in m for m in mine)
    view = str(await api(AZIZ, "GET", "/tenant"))
    assert "4500000" not in view and "3500000" not in view and "1000000" not in view


async def test_pay_day_without_price(api, make, join, clock, sent):
    await make(price=0, pay_day=5)
    await join(AZIZ)
    assert (await api(AZIZ, "GET", "/tenant"))["leases"][0] | {"next_due": "2027-01-05", "can_claim": False} == (await api(AZIZ, "GET", "/tenant"))["leases"][0]
    await tick(clock, "2027-01-02 10:00")
    await tick(clock, "2027-01-05 10:00")
    mine = [m for i, m, _ in sent if i == AZIZ]
    assert sum("день оплаты аренды" in m for m in mine) == 2


async def test_low_balance_once_a_day(api, make, join, clock, sent):
    from app.db import Session
    from app.models import Flat
    x = await make()
    await join(AZIZ)

    async def put(amount, at):
        async with Session() as s:
            (await s.get(Flat, x["flat_id"])).balances = {"electricity": {"amount": amount, "at": at}}
            await s.commit()

    def low():
        return [m.replace("\u00a0", " ") for i, m, _ in sent if i == AZIZ and "Пополните" in m]
    await put(60_000, "2027-01-02T09:00+05:00")
    await tick(clock, "2027-01-02 10:00")
    assert low() == []
    await put(30_000, "2027-01-02T10:30+05:00")
    for at in ("2027-01-02 10:31", "2027-01-02 18:00"):
        await tick(clock, at)
    assert len(low()) == 1 and "свет: осталось <b>30 000 сум</b> (2 января)" in low()[0]
    assert (await api(AZIZ, "GET", "/tenant"))["leases"][0]["low"] == ["electricity"]
    await put(-5_000, "2027-01-03T08:00+05:00")
    await tick(clock, "2027-01-03 10:00")
    assert len(low()) == 2 and "долг <b>5 000 сум</b>" in low()[1]
    assert any(i == OWNER and "Чиланзар, свет: долг" in m for i, m, _ in sent)
    await tick(clock, "2027-01-07 10:00")  # баланс старый: арендатор мог уже пополнить
    assert len(low()) == 2
    cfg = await api(OWNER, "GET", "/settings")
    assert (await api(OWNER, "PUT", "/settings", json=cfg | {"bill_low": 0}))["bill_low"] == 0


async def test_low_balance_found_after_ten(api, make, join, clock, sent):
    """До 10:00 никто не заходил: по вчерашнему балансу молчим, после проверки пишем сразу и один раз."""
    from app.db import Session
    from app.models import Flat
    x = await make()
    await join(AZIZ)

    async def put(amount, at):
        async with Session() as s:
            (await s.get(Flat, x["flat_id"])).balances = {"electricity": {"amount": amount, "at": at}}
            await s.commit()

    def low():
        return sum(i == AZIZ and "Пополните" in m for i, m, _ in sent)
    await put(20_000, "2027-01-01T22:00+05:00")
    await tick(clock, "2027-01-02 10:00")
    assert low() == 0
    await put(20_000, "2027-01-02T14:20+05:00")
    await tick(clock, "2027-01-02 14:21")
    assert low() == 1
    await put(10_000, "2027-01-02T18:30+05:00")
    await tick(clock, "2027-01-02 18:31")
    assert low() == 1

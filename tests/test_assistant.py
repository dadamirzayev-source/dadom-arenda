"""Вместо Gemini отвечает заготовленный сценарий: проверяется наша часть, а не ум модели."""
import json

import pytest

from app import ai, assistant
from app.ai import AiError
from app.config import config
from tests.conftest import AZIZ, OWNER


def say(text):
    return {"steps": [{"type": "thought", "signature": "s"}, {"type": "model_output", "content": [{"type": "text", "text": text}]}]}


def use(name, **args):
    return {"steps": [{"type": "thought", "signature": "s"}, {"type": "function_call", "id": "c1", "name": name, "arguments": args}]}


@pytest.fixture
def model(monkeypatch):
    class Model:
        plan, seen = [], []
    m = Model()
    m.plan, m.seen = [], []

    async def answer(rules, tools, steps):
        m.seen.append(json.loads(json.dumps({"system_instruction": rules, "tools": tools, "input": steps})))
        return m.plan.pop(0)

    async def hear(audio, mime, names):
        m.seen.append({"mime": mime, "names": names})
        if not (text := m.plan.pop(0)):
            raise AiError("ai_silent")
        return text
    monkeypatch.setattr(ai, "answer", answer)
    monkeypatch.setattr(ai, "hear", hear)
    monkeypatch.setattr(config, "ai_key", "k")
    return m


def result(m):
    return json.loads([s for s in m.seen[-1]["input"] if s["type"] == "function_result"][-1]["result"][0]["text"])


async def ask(api, text="?"):
    return await api(OWNER, "POST", "/assistant", json={"text": text})


async def test_off_without_key_and_closed_for_tenant(api, make, join, monkeypatch):
    monkeypatch.setattr(config, "ai_key", "")
    assert (await api(OWNER, "GET", "/me"))["ai"] is False
    assert (await api(OWNER, "POST", "/assistant", 503, json={"text": "?"}))["detail"] == "ai_off"
    monkeypatch.setattr(config, "ai_key", "k")
    await make()
    await join(AZIZ)
    assert (await api(AZIZ, "GET", "/me"))["ai"] is False
    await api(AZIZ, "POST", "/assistant", 403, json={"text": "?"})
    await api(AZIZ, "GET", "/assistant", 403)


async def test_reads_database_and_keeps_thoughts(api, make, model, clock):
    await make()
    clock.set("2027-01-08 12:00")
    model.plan = [use("flats"), say("Азиз должен 4 500 000 сум, просрочка 3 дня.")]
    a = await ask(api, "Кто должен?")
    assert "4 500 000" in a["text"]
    r = result(model)
    assert r["flats"][0]["debt"] == 4_500_000 and r["total_rent_debt"]["UZS"] == 4_500_000 and "tenant_phone" not in json.dumps(r)
    kinds = [s["type"] for s in model.seen[1]["input"]]
    assert kinds == ["user_input", "thought", "function_call", "function_result"]
    assert "2027-01-08 12:00" in model.seen[0]["system_instruction"] and "пятница" in model.seen[0]["system_instruction"]


async def test_every_reading_tool_works(api, make, model):
    x = await make()
    await api(OWNER, "POST", "/loans", 201, json=dict(side="lent", person="Рустам", amount=6_000_000))
    for name, args in (("flat_details", {"flat_id": x["flat_id"]}), ("operations", {"limit": 5}), ("operations", {"flat_id": x["flat_id"], "since": "2027-01-01"}),
                       ("month_report", {}), ("month_report", {"month": "2026-12"}), ("people_debts", {}), ("reminder_list", {})):
        model.plan = [use(name, **args), say("ок")]
        await ask(api)
        assert "error" not in json.dumps(result(model)), name
    for name, args in (("month_report", {"month": "декабрь"}), ("flat_details", {"flat_id": 999}), ("flat_details", {}), ("drop_all", {})):
        model.plan = [use(name, **args), say("не вышло")]
        await ask(api)
        assert "error" in result(model), name


async def test_invented_sum_is_not_shown(api, make, model):
    await make()
    model.plan = [use("flats"), say("Долг 7 300 000 сум"), say("Долга нет.")]
    assert (await ask(api))["text"] == "Долга нет."
    model.plan = [use("flats"), say("Долг 7 300 000 сум"), say("Долг 7 300 000 сум")]
    assert "Не уверен" in (await ask(api))["text"]


def test_numbers():
    f = assistant.unknown_numbers
    assert not f("4 500 000 сум, 450 $, 5 января 2027, +998 90 555 01 42, 05.01.2027", '{"price": 4500000}')
    assert f("5 000 000 сум", '{"price": 4500000}') == {"5000000"}


async def test_draft_works_only_after_yes(api, model):
    model.plan = [use("new_reminder", text="Вызвать мастера", date="2027-01-02"), say("Подготовил. Нажмите «Верно».")]
    a = await ask(api, "напомни завтра вызвать мастера")
    d = a["drafts"][0]
    assert d["text"] == "Напоминание: Вызвать мастера\n2 января, 10:00"
    assert (await api(OWNER, "GET", "/home"))["reminders"] == []
    await api(OWNER, "POST", f"/assistant/drafts/{d['id']}/yes")
    await api(OWNER, "POST", f"/assistant/drafts/{d['id']}/yes", 409)
    assert len((await api(OWNER, "GET", "/home"))["reminders"]) == 1
    assert (await api(OWNER, "GET", "/assistant"))[-1]["drafts"][0]["status"] == "yes"


async def test_correction_replaces_draft_and_no_cancels(api, model):
    model.plan = [use("new_operation", kind="out", amount=500_000, category="repair"), say("ок")]
    first = (await ask(api))["drafts"][0]
    model.plan = [use("new_operation", kind="out", amount=600_000, category="repair", note="кран"), say("ок")]
    second = (await ask(api, "нет, шестьсот"))["drafts"][0]
    assert model.seen[-1]["input"][0]["type"] == "user_input" and "600" in second["text"]
    await api(OWNER, "POST", f"/assistant/drafts/{first['id']}/yes", 409)
    await api(OWNER, "POST", f"/assistant/drafts/{second['id']}/no")
    assert await api(OWNER, "GET", "/ledger") == []


async def test_other_drafts(api, make, model, clock):
    x = await make()
    clock.set("2027-01-06 12:00")
    model.plan = [use("rent_payment", lease_id=x["id"], amount=2_000_000), say("ок")]
    d = (await ask(api))["drafts"][0]
    assert "Азиз, Чиланзар" in d["text"]
    await api(OWNER, "POST", f"/assistant/drafts/{d['id']}/yes")
    assert (await api(OWNER, "GET", "/home"))["debt"]["UZS"] == 2_500_000
    model.plan = [use("new_debt", side="lent", person="Рустам", amount=300, due="2027-02-01"), say("ок")]
    d = (await ask(api))["drafts"][0]
    assert d["text"].replace("\u00a0", " ") == "Дали в долг: Рустам, 300 $, вернуть до 1 февраля"
    await api(OWNER, "POST", f"/assistant/drafts/{d['id']}/yes")
    loan = (await api(OWNER, "GET", "/loans"))[0]
    model.plan = [use("debt_return", loan_id=loan["id"], amount=100), say("ок")]
    await api(OWNER, "POST", f"/assistant/drafts/{(await ask(api))['drafts'][0]['id']}/yes")
    assert (await api(OWNER, "GET", "/loans"))[0]["left"] == 200


async def test_wrong_drafts_go_back_to_model(api, model):
    for name, args in (("new_reminder", dict(text="х", date="2026-12-01")), ("new_reminder", dict(text="х", date="завтра")), ("debt_return", dict(loan_id=9, amount=5)),
                       ("rent_payment", dict(lease_id=9, amount=5)), ("new_operation", dict(kind="out", amount=-5, category="repair")), ("new_operation", dict(kind="out", amount=5, category="repair", flat_id=77))):
        model.plan = [use(name, **args), say("уточните")]
        a = await ask(api)
        assert a["drafts"] == [] and "error" in result(model), name


async def test_daily_limit(api, model, monkeypatch):
    monkeypatch.setattr(config, "ai_daily_limit", 1)
    model.plan = [say("да")]
    await ask(api)
    assert (await api(OWNER, "POST", "/assistant", 503, json={"text": "?"}))["detail"] == "ai_limit"


async def test_voice_in_app(api, make, model):
    await make()
    model.plan = ["Кто должен?"]
    r = await api(OWNER, "POST", "/assistant/voice", files={"audio": ("v", b"123", "audio/webm;codecs=opus")})
    assert r["text"] == "Кто должен?"
    assert model.seen[0]["mime"] == "audio/webm" and "Азиз" in model.seen[0]["names"]
    model.plan = [""]
    await api(OWNER, "POST", "/assistant/voice", 503, files={"audio": ("v", b"123", "audio/mp4")})
    await api(OWNER, "POST", "/assistant/voice", 422, files={"audio": ("v", b"123", "text/plain")})


async def test_bot_text_and_buttons(api, tg, model):
    model.plan = [use("new_reminder", text="Купить <кран>", date="2027-01-03", time="11:00"), say("Подготовил <это>.")]
    await tg.say(OWNER, text="напомни купить кран")
    card = tg.last(OWNER)
    assert "Купить &lt;кран&gt;" in card.text and "&lt;это&gt;" in tg.texts(OWNER)[-2]
    yes = card.reply_markup.inline_keyboard[0][0].callback_data
    await tg.press(AZIZ, yes)
    assert (await api(OWNER, "GET", "/home"))["reminders"] == []
    await tg.press(OWNER, yes)
    assert "записал" in tg.texts(OWNER)[-1] and len((await api(OWNER, "GET", "/home"))["reminders"]) == 1
    model.plan = []
    await tg.say(AZIZ, text="сколько у хозяина денег?")
    assert model.plan == [] and "Подготовил" not in tg.texts(AZIZ)[-1]


async def test_bot_tells_about_failure(tg, model, monkeypatch):
    async def busy(*a):
        raise AiError("ai_busy")
    monkeypatch.setattr(ai, "answer", busy)
    await tg.say(OWNER, text="привет")
    assert "не отвечает" in tg.texts(OWNER)[-1]

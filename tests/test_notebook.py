"""Квартиры из блокнота: чтение ничего не меняет, сохранение дополняет и не стирает."""
import io
import json

import pytest
from PIL import Image

from app import ai, notebook
from app.config import config
from tests.conftest import AZIZ, OWNER
from tests.test_openai import openai  # noqa: F401

EMPTY = {k: "" for k in notebook.FIELDS} | {"match_id": None}
TEXT = "Чиланзар 9 кв. свет 1234 5678 газ 555\nСергели: СДХ 777"


@pytest.fixture
def reader(monkeypatch):
    box = {"calls": [], "replies": []}

    async def read(rules, text, images, schema):
        box["calls"].append((rules, text, images))
        return box["replies"].pop(0)
    monkeypatch.setattr(ai, "read", read)
    return box


def picture():
    b = io.BytesIO()
    Image.new("RGB", (3000, 1500), "white").save(b, "PNG")
    return b.getvalue()


async def test_text_is_read_and_saved(api, reader):
    old = await api(OWNER, "POST", "/flats", 201, json={"title": "Сергели", "address": "дом 1", "note": "ключ у соседа", "accounts": {"gas": "42"}})
    reader["replies"] = [{"flats": [EMPTY | {"title": "Чиланзар", "electricity": "1234 5678", "gas": "556"},
                                    EMPTY | {"title": "Сергели", "sdh": "777", "note": "лифт", "match_id": old["id"]},
                                    EMPTY | {"title": "Чужая", "match_id": 999}, EMPTY]}]
    a, b, c = await api(OWNER, "POST", "/notebook", data={"text": TEXT})
    assert a["accounts"] == {"electricity": "12345678", "gas": "556"} and a["doubts"] == ["gas"]  # 556 в тексте нет
    assert b["flat_id"] == old["id"] and b["doubts"] == [] and c["flat_id"] is None
    assert len(await api(OWNER, "GET", "/flats")) == 1  # чтение ничего не записало
    await api(OWNER, "POST", "/notebook/save", 201, json={"flats": [a, b]})
    new = {f["title"]: f for f in await api(OWNER, "GET", "/flats")}
    assert new["Чиланзар"]["accounts"]["electricity"] == "12345678"
    s = new["Сергели"]
    assert s["accounts"] == {"gas": "42", "sdh": "777"} and s["address"] == "дом 1" and s["note"] == "ключ у соседа\nлифт"


async def test_photos_are_read_twice(api, reader):
    one = EMPTY | {"title": "К", "gas": "111", "water": "222", "sdh": "33?"}
    reader["replies"] = [{"flats": [one]}, {"flats": [one | {"water": "223"}]}]
    [r] = await api(OWNER, "POST", "/notebook", files=[("pictures", ("a.png", picture(), "image/png"))])
    assert r["doubts"] == ["water", "sdh"] and len(reader["calls"]) == 2
    with Image.open(io.BytesIO(reader["calls"][0][2][0])) as im:
        assert im.format == "JPEG" and im.size == (2000, 1000)


async def test_refusals(api, reader, monkeypatch):
    await api(AZIZ, "POST", "/notebook", 403, data={"text": "x"})
    await api(OWNER, "POST", "/notebook", 422, data={"text": " "})
    await api(OWNER, "POST", "/notebook", 422, files=[("pictures", ("a", b"zzz", "image/png"))])
    reader["replies"] = [{"flats": []}]
    await api(OWNER, "POST", "/notebook", 422, data={"text": "погода"})
    monkeypatch.setattr(notebook, "PER_DAY", 1)
    await api(OWNER, "POST", "/notebook", 503, data={"text": "x"})
    f = await api(OWNER, "POST", "/flats", 201, json={"title": "А"})
    # Одна ошибка отменяет всё сохранение
    for bad, code in (({"flat_id": None, "title": ""}, 422), ({"title": "Б", "accounts": {"gas": "1?"}}, 422), ({"flat_id": 999}, 404)):
        await api(OWNER, "POST", "/notebook/save", code, json={"flats": [{"title": "Новая"}, bad]})
    await api(OWNER, "POST", "/notebook/save", 422, json={"flats": [{"flat_id": f["id"]}, {"flat_id": f["id"]}]})
    assert [x["title"] for x in await api(OWNER, "GET", "/flats")] == ["А"]


async def test_openai_request(openai, monkeypatch):  # noqa: F811
    def message(text): return (200, {"output": [{"type": "message", "content": [{"type": "output_text", "text": text}]}]})
    openai.replies = [message('{"flats": []}'), message("извините"), (400, {"error": {"message": "invalid_image"}})]
    assert await ai.read("правила", "", [b"jpg"], notebook.SCHEMA) == {"flats": []}
    body = openai.got[0]
    assert body["store"] is False and body["text"]["format"]["strict"] is True
    assert [c["type"] for c in body["input"][0]["content"]] == ["input_text", "input_image"]
    assert body["input"][0]["content"][1]["image_url"].startswith("data:image/jpeg;base64,")
    for _ in range(2):
        with pytest.raises(ai.AiError, match="ai_read"):
            await ai.read("", "x", [], notebook.SCHEMA)
    # Строгая схема OpenAI требует перечислить все поля
    item = notebook.SCHEMA["properties"]["flats"]["items"]
    assert set(item["required"]) == set(item["properties"]) and json.dumps(notebook.SCHEMA)
    assert config.ai_key == "sk-test"

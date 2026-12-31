"""Поддельный сервер OpenAI проверяет, что запросы собраны как в документации."""
import base64
import json

import pytest
from aiohttp import web
from aiohttp.test_utils import TestServer

from app import ai, ai_openai
from app.ai import AiError
from app.config import config


@pytest.fixture
async def openai(monkeypatch):
    class Fake:
        got, replies = [], []
    f = Fake()
    f.got, f.replies = [], []

    async def http(r):
        if r.path.endswith("transcriptions"):
            form = await r.post()
            f.got.append({k: (v if isinstance(v, str) else (v.filename, v.content_type)) for k, v in form.items()} | {"langs": form.getall("languages[]", [])})
        else:
            f.got.append(await r.json())
        f.auth = r.headers["Authorization"]
        status, body = f.replies.pop(0)
        return web.json_response(body, status=status)

    async def ws(r):
        s = web.WebSocketResponse()
        await s.prepare(r)
        await s.send_json({"type": "session.created"})
        f.got.append(json.loads((await s.receive()).data))
        for chunk in (b"\1\0" * 2400, b"\2\0" * 2400):
            await s.send_json({"type": "response.output_audio.delta", "delta": base64.b64encode(chunk).decode()})
        await s.send_json({"type": "response.done", "response": {"status": "completed"}})
        return s
    app = web.Application()
    app.router.add_post("/v1/responses", http)
    app.router.add_post("/v1/audio/transcriptions", http)
    app.router.add_get("/v1/realtime", ws)
    server = TestServer(app)
    await server.start_server()
    base = str(server.make_url("/v1"))
    monkeypatch.setattr(ai_openai, "HOST", base)
    monkeypatch.setattr(ai_openai, "WS", base)
    monkeypatch.setattr(ai_openai, "hint_languages", True)
    monkeypatch.setattr(config, "ai_key", "sk-test")

    async def nap(_): ...
    monkeypatch.setattr(ai_openai, "sleep", nap)
    yield f
    await server.close()


async def test_answer_and_function_round_trip(openai):
    thought = {"type": "reasoning", "id": "rs_1", "encrypted_content": "x", "summary": []}
    call = {"type": "function_call", "id": "fc_1", "call_id": "call_1", "name": "flats", "arguments": "{\"a\": 1}"}
    openai.replies = [(200, {"output": [thought, call]}), (200, {"output": [{"type": "message", "content": [{"type": "output_text", "text": "Готово"}]}]})]
    steps = [{"type": "user_input", "content": [{"type": "text", "text": "Кто?"}]}]
    tools = [{"type": "function", "name": "flats", "description": "д", "parameters": {"type": "object", "properties": {}}}]
    r = await ai.answer("правила", tools, steps)
    assert r["steps"][1]["arguments"] == {"a": 1} and r["steps"][1]["id"] == "call_1"
    steps += r["steps"] + [{"type": "function_result", "name": "flats", "call_id": "call_1", "result": [{"type": "text", "text": "[]"}]}]
    assert ai.text_of(await ai.answer("правила", tools, steps)) == "Готово"
    first, second = openai.got
    assert openai.auth == "Bearer sk-test" and first["store"] is False and first["instructions"] == "правила" and first["tools"][0]["strict"] is False
    assert second["input"] == [{"role": "user", "content": "Кто?"}, thought, call, {"type": "function_call_output", "call_id": "call_1", "output": "[]"}]


async def test_hear_falls_back_without_uzbek_hint(openai):
    openai.replies = [(400, {"error": {"message": "unsupported language uz"}}), (200, {"text": " Kim qarz? "}), (200, {"text": "Кто?"})]
    assert await ai.hear(b"1", "audio/ogg", ["Азиз <b>"]) == "Kim qarz?"
    await ai.hear(b"1", "audio/m4a", [])
    a, b, c = openai.got
    assert a["langs"] == ["uz", "ru"] and b["langs"] == [] and c["langs"] == []
    assert a["file"] == ("voice.ogg", "audio/ogg") and c["file"][0] == "voice.m4a" and "Азиз b" in a["prompt"]


async def test_speak_gives_voice_message(openai):
    sound = await ai.speak("Долга нет")
    assert sound[:4] == b"RIFF" and len(sound) == 44 + 9600
    assert ai.to_voice(sound)[:4] == b"OggS"
    r = openai.got[0]["response"]
    assert r["output_modalities"] == ["audio"] and r["input"][0]["content"][0]["text"] == "Долга нет"


async def test_errors(openai, monkeypatch):
    for status, body, code in ((401, {}, "ai_key"), (429, {"error": {"code": "insufficient_quota"}}, "ai_money")):
        openai.replies = [(status, body)]
        with pytest.raises(AiError, match=code):
            await ai.answer("", [], [])
    openai.replies = [(503, {}), (429, {})]
    with pytest.raises(AiError, match="ai_busy"):
        await ai.answer("", [], [])
    openai.replies = [(200, {"text": ""})]
    with pytest.raises(AiError, match="ai_silent"):
        await ai.hear(b"1", "audio/ogg", [])

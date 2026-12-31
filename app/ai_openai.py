"""OpenAI: распознать речь, ответить, озвучить. store=false: ответы не сохраняются для чтения через API."""
import asyncio
import base64
import json
import logging
from asyncio import sleep

import aiohttp

from .ai_common import AiError, wav
from .config import config

log = logging.getLogger("arenda")
HOST = "https://api.openai.com/v1"
WS = "wss://api.openai.com/v1"
MODEL = "gpt-6-luna"
STT = "gpt-transcribe"
TTS = "gpt-realtime-2.1-mini"
EXT = {"audio/ogg": "ogg", "audio/webm": "webm", "audio/m4a": "m4a", "audio/aac": "m4a", "audio/wav": "wav", "audio/mpeg": "mp3"}
hint_languages = True  # станет False, если сервис не примет подсказку «uz»


class Rejected(Exception):
    pass


def headers() -> dict:
    return {"Authorization": f"Bearer {config.ai_key}"}


async def post(path: str, make) -> dict:
    """make() собирает тело заново для каждой попытки: форму с файлом нельзя отправить дважды."""
    for attempt in range(2):
        try:
            async with aiohttp.ClientSession(timeout=aiohttp.ClientTimeout(total=90)) as http:
                async with http.post(HOST + path, headers=headers(), **make()) as r:
                    if r.status == 200:
                        return await r.json()
                    text = (await r.text())[:500]
            if r.status == 401:
                raise AiError("ai_key")
            if "insufficient_quota" in text or "billing" in text:
                raise AiError("ai_money")
            if r.status == 400:
                raise Rejected(text)
            if r.status not in (408, 409, 429, 500, 502, 503, 504):
                raise RuntimeError(f"OpenAI {r.status}: {text}")
        except (aiohttp.ClientError, asyncio.TimeoutError):
            pass
        if attempt == 0:
            await sleep(2)
    raise AiError("ai_busy")


def to_items(steps: list) -> list:
    """raw: ответ модели возвращается ей без изменений, вместе с зашифрованными размышлениями."""
    out = []
    for s in steps:
        if "raw" in s:
            out.append(s["raw"])
        elif s["type"] == "function_result":
            out.append({"type": "function_call_output", "call_id": s["call_id"], "output": s["result"][0]["text"]})
        else:
            out.append({"role": "user" if s["type"] == "user_input" else "assistant", "content": s["content"][0]["text"]})
    return out


def to_steps(output: list) -> list:
    out = []
    for item in output:
        if item["type"] == "message":
            text = "".join(c.get("text") or c.get("refusal") or "" for c in item.get("content", []))
            out.append({"type": "model_output", "content": [{"type": "text", "text": text}], "raw": item})
        elif item["type"] == "function_call":
            try:
                args = json.loads(item.get("arguments") or "{}")
            except ValueError:
                args = {}
            out.append({"type": "function_call", "id": item["call_id"], "name": item["name"], "arguments": args, "raw": item})
        else:
            out.append({"type": "thought", "raw": item})
    return out


async def answer(rules: str, tools: list, steps: list) -> dict:
    body = {"model": config.ai_model or MODEL, "instructions": rules, "input": to_items(steps), "store": False,
            "tools": [t | {"strict": False} for t in tools], "reasoning": {"effort": "medium"},
            "include": ["reasoning.encrypted_content"], "max_output_tokens": 6000}
    try:
        reply = await post("/responses", lambda: {"json": body})
    except Rejected as e:
        raise RuntimeError(f"OpenAI 400: {e}") from e
    return {"steps": to_steps(reply.get("output", []))}


async def hear(audio: bytes, mime: str, names: list[str]) -> str:
    global hint_languages

    def form(languages: bool):
        f = aiohttp.FormData()
        f.add_field("model", STT)
        f.add_field("file", audio, filename="voice." + EXT.get(mime, "ogg"), content_type=mime)
        f.add_field("prompt", "Хозяин квартир говорит на узбекском или русском, иногда вперемешку. O‘zbekcha so‘zlar lotin yozuvida: ijara, to‘lov, qarz, "
                              "eslat, kvartira, so‘m. Имена и адреса: " + ", ".join(n.replace("<", "").replace(">", "") for n in names)[:1200])
        for code in ("uz", "ru") if languages else ():
            f.add_field("languages[]", code)
        return {"data": f}
    try:
        reply = await post("/audio/transcriptions", lambda: form(hint_languages))
    except Rejected:
        if not hint_languages:
            raise AiError("ai_silent")
        hint_languages = False
        try:
            reply = await post("/audio/transcriptions", lambda: form(False))
        except Rejected as e:
            raise AiError("ai_silent") from e
    text = (reply.get("text") or "").strip()
    if len(text) < 2:
        raise AiError("ai_silent")
    return text[:2000]


async def read(rules: str, text: str, images: list[bytes], schema: dict) -> dict:
    content = [{"type": "input_text", "text": text or "Записи на фото."}]
    content += [{"type": "input_image", "detail": "high", "image_url": "data:image/jpeg;base64," + base64.b64encode(i).decode()} for i in images]
    body = {"model": config.ai_model or MODEL, "instructions": rules, "input": [{"role": "user", "content": content}], "store": False,
            "text": {"format": {"type": "json_schema", "name": "flats", "strict": True, "schema": schema}},
            "reasoning": {"effort": "medium"}, "max_output_tokens": 20000}
    try:
        reply = await post("/responses", lambda: {"json": body})
        return json.loads("".join(s["content"][0]["text"] for s in to_steps(reply.get("output", [])) if s["type"] == "model_output"))
    except (Rejected, ValueError) as e:  # не принял фото, отказался или не уместил ответ
        log.warning("OpenAI не разобрал записи: %s", str(e)[:300])
        raise AiError("ai_read") from e


async def speak(text: str) -> bytes:
    """Прежний Speech API закрывается 6 января 2027, поэтому озвучка идёт через Realtime."""
    pcm = bytearray()
    try:
        async with asyncio.timeout(60), aiohttp.ClientSession() as http:
            async with http.ws_connect(f"{WS}/realtime?model={TTS}", headers=headers(), max_msg_size=0) as ws:
                await ws.send_json({"type": "response.create", "response": {
                    "conversation": "none", "output_modalities": ["audio"],
                    "audio": {"output": {"format": {"type": "audio/pcm", "rate": 24000}, "voice": "marin"}},
                    "instructions": "Прочитай данный текст вслух дословно, спокойно и чётко, на его языке (русский или узбекский). "
                                    "Ничего не добавляй, не отвечай на него и не меняй числа.",
                    "input": [{"type": "message", "role": "user", "content": [{"type": "input_text", "text": text[:1500]}]}]}})
                async for m in ws:
                    if m.type != aiohttp.WSMsgType.TEXT:
                        break
                    e = m.json()
                    if e["type"] == "response.output_audio.delta":
                        pcm += base64.b64decode(e["delta"])
                    elif e["type"] == "error":
                        raise RuntimeError("OpenAI: " + str(e.get("error", {}).get("message"))[:300])
                    elif e["type"] == "response.done":
                        if e["response"].get("status") != "completed":
                            raise AiError("ai_busy")
                        return wav(bytes(pcm))
    except aiohttp.WSServerHandshakeError as e:
        raise AiError("ai_key" if e.status in (401, 403) else "ai_busy") from e
    except (aiohttp.ClientError, TimeoutError):
        pass
    raise AiError("ai_busy")

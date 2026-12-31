"""Gemini: распознать речь, ответить, озвучить. store=false: Google не хранит переписку для чтения через API."""
import asyncio
import base64
import json

import aiohttp

from .config import config
from .ai_common import AiError, parts, text_of

MODEL = "gemini-3.8-flash"
TTS = "gemini-3.8-flash-lite-tts"
URL = "https://generativelanguage.googleapis.com/v1beta/interactions"


async def answer(rules: str, tools: list, steps: list) -> dict:
    return await call({"model": config.ai_model or MODEL, "system_instruction": rules, "tools": tools, "input": steps,
                       "generation_config": {"thinking_level": "low", "max_output_tokens": 3000}})


async def call(body: dict) -> dict:
    timeout = aiohttp.ClientTimeout(total=60)
    for attempt in range(2):
        try:
            async with aiohttp.ClientSession(timeout=timeout) as http:
                async with http.post(URL, json=body | {"store": False}, headers={"x-goog-api-key": config.ai_key}) as r:
                    if r.status == 200:
                        return await r.json()
                    text = (await r.text())[:500]
                    if r.status in (400, 401, 403) and "key" in text.lower():
                        raise AiError("ai_key")
                    if r.status not in (429, 500, 502, 503, 504):
                        raise RuntimeError(f"Gemini {r.status}: {text}")
        except (aiohttp.ClientError, asyncio.TimeoutError):
            pass
        if attempt == 0:
            await asyncio.sleep(2)
    raise AiError("ai_busy")


async def hear(audio: bytes, mime: str, names: list[str]) -> str:
    """Речь в текст. Имена и адреса подсказываются, чтобы они распознались без ошибок."""
    reply = await call({
        "model": config.ai_model or MODEL,
        "input": [{"type": "user_input", "content": [
            {"type": "text", "text": "Запиши дословно, что сказано. Речь на русском или узбекском, иногда вперемешку: оставь язык как есть, "
                                     "не переводи, узбекский пиши латиницей. Верни только сказанное. Если речи нет, верни слово ПУСТО. "
                                     "Могут встретиться: " + ", ".join(names)[:1500]},
            {"type": "audio", "data": base64.b64encode(audio).decode(), "mime_type": mime}]}],
        "generation_config": {"thinking_level": "low", "max_output_tokens": 2000}})
    text = text_of(reply).strip("«»\" \n")
    if not text or text.upper().startswith("ПУСТО"):
        raise AiError("ai_silent")
    return text[:2000]


async def read(rules: str, text: str, images: list[bytes], schema: dict) -> dict:
    content = [{"type": "text", "text": text or "Записи на фото."}]
    content += [{"type": "image", "data": base64.b64encode(i).decode(), "mime_type": "image/jpeg"} for i in images]
    reply = await call({"model": config.ai_model or MODEL, "input": [{"type": "user_input", "content": content}],
                        "system_instruction": rules + "\nВерни только JSON по этой схеме, без пояснений: " + json.dumps(schema),
                        "generation_config": {"thinking_level": "low", "max_output_tokens": 20000}})
    found = text_of(reply)
    try:
        return json.loads(found[found.index("{"):found.rindex("}") + 1])
    except ValueError as e:
        raise AiError("ai_read") from e


async def speak(text: str) -> bytes:
    """Текст в речь, WAV."""
    reply = await call({"model": TTS,
                        "input": [{"type": "user_input", "content": [{"type": "text", "text": text[:1500]}]}],
                        "response_format": {"type": "audio"},
                        "generation_config": {"speech_config": [{"voice": "Kore"}]}})
    found = parts(reply, "audio")
    if not found:
        raise AiError("ai_busy")
    return base64.b64decode(found[0]["data"])

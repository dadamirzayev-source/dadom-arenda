"""Связь с Gemini: распознать речь, ответить, озвучить. Ключ хранится только на сервере.
store=false: Google не сохраняет переписку для повторного чтения через API."""
import asyncio
import base64
import io

import aiohttp
import av

from .config import config

URL = "https://generativelanguage.googleapis.com/v1beta/interactions"


class AiError(Exception):
    """Код: ai_off, ai_key, ai_busy, ai_limit, ai_silent."""


async def call(body: dict) -> dict:
    if not config.ai_key:
        raise AiError("ai_off")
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


def parts(reply: dict, kind: str) -> list[dict]:
    return [c for step in reply.get("steps", []) if step.get("type") == "model_output"
            for c in step.get("content", []) if c.get("type") == kind]


def text_of(reply: dict) -> str:
    return "".join(c.get("text", "") for c in parts(reply, "text")).strip()


async def hear(audio: bytes, mime: str, names: list[str]) -> str:
    """Речь в текст. Имена и адреса подсказываются, чтобы они распознались без ошибок."""
    reply = await call({
        "model": config.ai_model,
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


async def speak(text: str) -> bytes:
    """Текст в речь, WAV."""
    reply = await call({"model": config.tts_model,
                        "input": [{"type": "user_input", "content": [{"type": "text", "text": text[:1500]}]}],
                        "response_format": {"type": "audio"},
                        "generation_config": {"speech_config": [{"voice": "Kore"}]}})
    found = parts(reply, "audio")
    if not found:
        raise AiError("ai_busy")
    return base64.b64decode(found[0]["data"])


def to_voice(wav: bytes) -> bytes:
    """Telegram показывает голосовым сообщением только OGG с кодеком Opus."""
    out = io.BytesIO()
    with av.open(io.BytesIO(wav)) as src, av.open(out, "w", format="ogg") as dst:
        stream = dst.add_stream("libopus", rate=48000, layout="mono")
        resampler = av.AudioResampler(format="s16", layout="mono", rate=48000, frame_size=960)
        for frame in src.decode(audio=0):
            for f in resampler.resample(frame):
                dst.mux(stream.encode(f))
        for f in resampler.resample(None):
            dst.mux(stream.encode(f))
        dst.mux(stream.encode(None))
    return out.getvalue()

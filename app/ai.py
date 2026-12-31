"""Выбирает сервис по ключу: sk-... это OpenAI, иначе Gemini.
Остальная программа работает с одним видом шагов: user_input, model_output, function_call, function_result."""
from . import ai_gemini, ai_openai
from .ai_common import AiError, text_of, to_voice
from .config import config


def service():
    if not config.ai_key:
        raise AiError("ai_off")
    return ai_openai if config.ai_key.startswith("sk-") else ai_gemini


async def answer(rules: str, tools: list, steps: list) -> dict:
    return await service().answer(rules, tools, steps)


async def hear(audio: bytes, mime: str, names: list[str]) -> str:
    return await service().hear(audio, mime, names)


async def read(rules: str, text: str, images: list[bytes], schema: dict) -> dict:
    """Записи и фото (JPEG) в готовые поля по схеме."""
    return await service().read(rules, text, images, schema)


async def speak(text: str) -> bytes:
    """Текст в речь, WAV."""
    return await service().speak(text)


__all__ = ["AiError", "answer", "hear", "read", "speak", "text_of", "to_voice"]

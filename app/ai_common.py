import io
import wave

import av


class AiError(Exception):
    """Код: ai_off, ai_key, ai_money, ai_busy, ai_limit, ai_silent, ai_read."""


def parts(reply: dict, kind: str) -> list[dict]:
    return [c for step in reply.get("steps", []) if step.get("type") == "model_output"
            for c in step.get("content", []) if c.get("type") == kind]


def text_of(reply: dict) -> str:
    return "".join(c.get("text", "") for c in parts(reply, "text")).strip()


def wav(pcm: bytes, rate: int = 24000) -> bytes:
    out = io.BytesIO()
    with wave.open(out, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(rate)
        w.writeframes(pcm)
    return out.getvalue()


def to_voice(sound: bytes) -> bytes:
    """Telegram показывает голосовым сообщением только OGG с кодеком Opus."""
    out = io.BytesIO()
    with av.open(io.BytesIO(sound)) as src, av.open(out, "w", format="ogg") as dst:
        stream = dst.add_stream("libopus", rate=48000, layout="mono")
        resampler = av.AudioResampler(format="s16", layout="mono", rate=48000, frame_size=960)
        for frame in src.decode(audio=0):
            for f in resampler.resample(frame):
                dst.mux(stream.encode(f))
        for f in resampler.resample(None):
            dst.mux(stream.encode(f))
        dst.mux(stream.encode(None))
    return out.getvalue()

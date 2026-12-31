import asyncio
import io
import uuid

from PIL import Image, ImageOps, UnidentifiedImageError

from .config import config

FOLDER = config.data_dir / "photos"
MAX_BYTES = 15 * 1024 * 1024


def _save(raw: bytes) -> str:
    """Пересохраняет снимок: уменьшает и убирает координаты съёмки из файла."""
    with Image.open(io.BytesIO(raw)) as im:
        im = ImageOps.exif_transpose(im).convert("RGB")
        im.thumbnail((1800, 1800))
        name = f"{uuid.uuid4().hex}.jpg"
        FOLDER.mkdir(parents=True, exist_ok=True)
        im.save(FOLDER / name, "JPEG", quality=82)
    return name


async def save(raw: bytes) -> str:
    if len(raw) > MAX_BYTES:
        raise ValueError("big")
    try:
        return await asyncio.to_thread(_save, raw)
    except (UnidentifiedImageError, OSError, Image.DecompressionBombError) as e:
        raise ValueError("image") from e

import asyncio
import io
import uuid

from PIL import Image, ImageOps, UnidentifiedImageError

from .config import config

FOLDER = config.data_dir / "photos"
MAX_BYTES = 15 * 1024 * 1024


def _save(raw: bytes, side: int) -> str:
    """Пересохраняет снимок: уменьшает и убирает координаты съёмки из файла."""
    with Image.open(io.BytesIO(raw)) as im:
        im = ImageOps.exif_transpose(im).convert("RGB")
        im.thumbnail((side, side))
        name = f"{uuid.uuid4().hex}.jpg"
        FOLDER.mkdir(parents=True, exist_ok=True)
        im.save(FOLDER / name, "JPEG", quality=82)
    return name


def write(data: bytes, kind: str) -> str:
    name = f"{uuid.uuid4().hex}.{kind}"
    FOLDER.mkdir(parents=True, exist_ok=True)
    (FOLDER / name).write_bytes(data)
    return name


async def shrink(raw: bytes, side: int) -> bytes:
    """Уменьшенный снимок в памяти, на диск не попадает."""
    def work():
        with Image.open(io.BytesIO(raw)) as im:
            im = ImageOps.exif_transpose(im).convert("RGB")
            im.thumbnail((side, side))
            out = io.BytesIO()
            im.save(out, "JPEG", quality=88)
            return out.getvalue()
    if len(raw) > MAX_BYTES:
        raise ValueError("big")
    try:
        return await asyncio.to_thread(work)
    except (UnidentifiedImageError, OSError, Image.DecompressionBombError) as e:
        raise ValueError("image") from e


async def save(raw: bytes, side: int = 1800) -> str:
    if len(raw) > MAX_BYTES:
        raise ValueError("big")
    try:
        return await asyncio.to_thread(_save, raw, side)
    except (UnidentifiedImageError, OSError, Image.DecompressionBombError) as e:
        raise ValueError("image") from e

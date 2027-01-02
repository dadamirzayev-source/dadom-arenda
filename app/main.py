import asyncio
import contextlib
import logging
from pathlib import Path

from aiogram import Bot
from aiogram.client.default import DefaultBotProperties
from aiogram.types import MenuButtonWebApp, WebAppInfo
from fastapi import FastAPI, Request
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from sqlalchemy import text

from . import jobs, notify
from .api import api
from .money import money_api
from .assistant import ai_api
from .bot import dispatcher
from .cabinets import cabinet_api
from .config import config
from .devices import device_api
from .notebook import book_api
from .update import update_api
from .db import Session

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s %(message)s")
WEB = Path(__file__).resolve().parent.parent / "web" / "dist"


async def polling(bot: Bot) -> None:
    dp = dispatcher()
    while True:
        try:
            await bot.set_chat_menu_button(menu_button=MenuButtonWebApp(text="Ochish / Открыть", web_app=WebAppInfo(url=config.app_url)))
            await dp.start_polling(bot, handle_signals=False, close_bot_session=False)
            return
        except asyncio.CancelledError:
            raise
        except Exception:
            notify.log.exception("Нет связи с Telegram, повтор через 15 секунд")
            await asyncio.sleep(15)


@contextlib.asynccontextmanager
async def lifespan(app: FastAPI):
    notify.bot = Bot(config.bot_token, default=DefaultBotProperties(parse_mode="HTML"))
    tasks = [asyncio.create_task(polling(notify.bot)), asyncio.create_task(jobs.loop())]
    yield
    for task in tasks:
        task.cancel()
    await asyncio.gather(*tasks, return_exceptions=True)
    await notify.bot.session.close()


app = FastAPI(title="Dadom Arenda", lifespan=lifespan, docs_url=None, redoc_url=None, openapi_url=None)
app.include_router(api)
app.include_router(money_api)
app.include_router(ai_api)
app.include_router(device_api)
app.include_router(book_api)
app.include_router(cabinet_api)
app.include_router(update_api)


@app.exception_handler(Exception)
async def crash(request: Request, e: Exception):
    notify.log.error("Ошибка %s %s", request.method, request.url.path, exc_info=e)
    await notify.alert(f"{request.method} {request.url.path}: {type(e).__name__}: {e}")
    return JSONResponse({"detail": "server"}, 500)


@app.get("/health")
async def health():
    async with Session() as s:
        await s.execute(text("select 1"))
    return {"ok": True}


if WEB.exists():
    app.mount("/assets", StaticFiles(directory=WEB / "assets"))

    @app.get("/")
    async def index():
        return FileResponse(WEB / "index.html", headers={"Cache-Control": "no-cache"})

    @app.get("/manifest.webmanifest")
    async def manifest():
        return FileResponse(WEB / "manifest.webmanifest", media_type="application/manifest+json")

    @app.get("/icon.png")
    async def icon():
        return FileResponse(WEB / "icon.png")

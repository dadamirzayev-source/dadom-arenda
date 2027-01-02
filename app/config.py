from pathlib import Path
from zoneinfo import ZoneInfo

from pydantic_settings import BaseSettings, SettingsConfigDict


class Config(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    bot_token: str
    # Telegram ID отца: ему приходят сводки и сообщения арендаторов
    owner_id: int
    # Telegram ID программиста: видит всё то же и получает сообщения об ошибках
    admin_id: int | None = None
    # Адрес мини-приложения, обязательно https://
    app_url: str
    database_url: str
    data_dir: Path = Path("/data")
    timezone: str = "Asia/Tashkent"
    # Помощник и голос. Без ключа программа работает, просто без них
    ai_key: str = ""
    ai_model: str = ""  # пусто: обычная модель выбранного сервиса
    # Сколько вопросов в день: защита от неожиданного счёта
    ai_daily_limit: int = 100
    # Ключ, которым зашифрованы пароли от кабинетов коммуналки. Создаёт install.sh
    vault_key: str = ""
    # Сколько действует вход, выданный Telegram при открытии приложения
    init_data_ttl: int = 24 * 3600

    @property
    def tz(self) -> ZoneInfo:
        return ZoneInfo(self.timezone)

    @property
    def staff(self) -> set[int]:
        return {i for i in (self.owner_id, self.admin_id) if i}


config = Config()

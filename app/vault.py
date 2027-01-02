"""Шифрование того, что нельзя хранить открыто: пароли от кабинетов и фото документов.
Ключ лежит в .env отдельно от базы и фото, поэтому их копия без него бесполезна."""
from cryptography.fernet import Fernet
from fastapi import HTTPException

from .config import config


def vault() -> Fernet:
    if not config.vault_key:
        raise HTTPException(503, "vault")
    return Fernet(config.vault_key)

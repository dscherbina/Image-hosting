import uuid
from io import BytesIO
from pathlib import Path

from PIL import Image

import config


def extract_extension(filename: str) -> str:
    return Path(filename).suffix.lower().lstrip(".")


def validate(filename: str, data: bytes) -> str | None:
    if extract_extension(filename) not in config.ALLOWED_EXTENSIONS:
        allowed = ", ".join(f".{ext}" for ext in sorted(config.ALLOWED_EXTENSIONS))
        return f"Непідтримуваний формат файлу ({filename}). Можна: {allowed}"

    if len(data) > config.MAX_FILE_SIZE:
        size_mb = len(data) / 1024 / 1024
        limit_mb = config.MAX_FILE_SIZE // 1024 // 1024
        return f"Файл {filename} завеликий ({size_mb:.1f} МБ), максимум {limit_mb} МБ"

    try:
        Image.open(BytesIO(data)).verify()
    except Exception:
        return f"Файл {filename} не є коректним зображенням"

    return None


def unique_name(original_name: str) -> str:
    return f"{uuid.uuid4().hex}.{extract_extension(original_name)}"
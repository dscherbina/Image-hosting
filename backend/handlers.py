import hashlib
import logging
from http.server import BaseHTTPRequestHandler

import config
import db
from multipart import parse_file
from validators import extract_extension, unique_name, validate
from datetime import datetime, time

def health(request: BaseHTTPRequestHandler):
    request.send_json({"success": True})

def serialize_image(image: dict) -> dict:
    deleted_at = image["deleted_at"]
    return {
        "id": image["id"],
        "filename": image["filename"],
        "original_name": image["original_name"],
        "size_kb": round(image["size"] / 1024, 1),
        "upload_time": image["upload_time"].strftime("%Y-%m-%d %H:%M:%S"),
        "file_type": image["file_type"],
        "views": image["views"],
        "deleted_at": deleted_at.strftime("%Y-%m-%d %H:%M:%S") if deleted_at else None,
        "url": f"/images/{image['filename']}",
    }

def parse_date(value: str, end_of_day: bool = False) -> datetime:
    day = datetime.strptime(value, "%Y-%m-%d")
    if end_of_day:
        return datetime.combine(day.date(), time.max)
    return day

def upload(request: BaseHTTPRequestHandler):
    length = int(request.headers.get("Content-Length") or 0)
    if length > config.MAX_FILE_SIZE + 64 * 1024:
        logging.error(f"Завеликий запит ({length} байт)")
        request.send_json({"error": "Файл завеликий, максимум 5 МБ"}, 413)
        return

    body = request.rfile.read(length)
    original_name, data = parse_file(request.headers.get("Content-Type", ""), body)

    if not original_name or data is None:
        logging.error("Запит без файлу (поле file)")
        request.send_json({"error": "Файл не обрано"}, 400)
        return

    error = validate(original_name, data)
    if error:
        logging.error(error)
        request.send_json({"error": error}, 400)
        return

    image_hash = hashlib.sha256(data).hexdigest()
    created = False
    path = None

    try:
        with db.get_connection() as conn:
            db.lock_hash(conn, image_hash)
            existing_filename = db.find_filename_by_hash(conn, image_hash)

            if existing_filename is None:
                filename = unique_name(original_name)
                path = config.IMAGES_DIR / filename
                created = True
                path.write_bytes(data)
            else:
                filename = existing_filename
                path = config.IMAGES_DIR / filename
                if not path.exists():
                    path.write_bytes(data)

            file_type = extract_extension(filename)
            image_id = db.save_metadata(
                conn, filename, original_name, len(data), file_type, image_hash
            )
    except Exception:
        if created and path is not None:
            path.unlink(missing_ok=True)
        logging.exception(f"Не вдалося зберегти {original_name}")
        request.send_json({"error": "Помилка бази даних, файл не збережено"}, 500)
        return

    if created:
        logging.info(f"Зображення {filename} завантажено (оригінал: {original_name}, id: {image_id})")
    else:
        logging.info(
            f"Зображення {original_name} уже є на диску як {filename}, новий файл не створено (id: {image_id})"
        )

    request.send_json(
        {
            "id": image_id,
            "filename": filename,
            "original_name": original_name,
            "url": f"/images/{filename}",
        },
        201,
    )

def images_list(request: BaseHTTPRequestHandler):
    def param(name: str) -> str:
        return request.query.get(name, [""])[0].strip()

    try:
        page = int(param("page") or "1")
    except ValueError:
        page = 1

    filters = {}
    if param("search"):
        filters["search"] = param("search")
    if param("file_type"):
        filters["file_type"] = param("file_type").lower().lstrip(".")

    try:
        if param("date_from"):
            filters["date_from"] = parse_date(param("date_from"))
        if param("date_to"):
            filters["date_to"] = parse_date(param("date_to"), end_of_day=True)
    except ValueError:
        logging.error("Список: некоректна дата у фільтрі (очікується РРРР-ММ-ДД)")
        request.send_json({"error": "Некоректна дата, формат РРРР-ММ-ДД"}, 400)
        return

    images, total, page, pages = db.search_images(filters, page, config.PER_PAGE)
    request.send_json(
        {
            "items": [serialize_image(image) for image in images],
            "total": total,
            "page": page,
            "pages": pages,
            "per_page": config.PER_PAGE,
        }
    )

def delete_image(request: BaseHTTPRequestHandler):
    image_id = int(request.params["id"])
    filename = db.soft_delete(image_id)

    if filename is None:
        logging.error(f"Видалення: зображення з id {image_id} не знайдено")
        request.send_json({"error": "Зображення не знайдено"}, 404)
        return

    logging.info(f"Зображення {filename} (id {image_id}) переміщено до кошика")
    request.send_json({"success": True})

def image_info(request: BaseHTTPRequestHandler):
    image_id = int(request.params["id"])
    image = db.increment_views(image_id)

    if image is None:
        logging.error(f"Перегляд: зображення з id {image_id} не знайдено")
        request.send_json({"error": "Зображення не знайдено"}, 404)
        return

    request.send_json(serialize_image(image))


def popular_images(request: BaseHTTPRequestHandler):
    try:
        limit = int(request.query.get("limit", ["5"])[0])
    except ValueError:
        limit = 5
    limit = min(max(limit, 1), 50)

    images = db.get_popular(limit)
    request.send_json({"items": [serialize_image(image) for image in images]})

def stats(request: BaseHTTPRequestHandler):
    data = db.get_stats()
    request.send_json(
        {
            "total_files": data["total_files"],
            "total_size_bytes": data["total_size"],
            "total_size_kb": round(data["total_size"] / 1024, 1),
            "by_type": [
                {
                    "file_type": item["file_type"],
                    "count": item["count"],
                    "size_bytes": item["size"],
                    "size_kb": round(item["size"] / 1024, 1),
                }
                for item in data["by_type"]
            ],
        }
    )


def image_stats(request: BaseHTTPRequestHandler):
    image_id = int(request.params["id"])
    data = db.get_image_stats(image_id)

    if data is None:
        logging.error(f"Статистика: зображення з id {image_id} не знайдено")
        request.send_json({"error": "Зображення не знайдено"}, 404)
        return

    request.send_json(
        {
            "id": image_id,
            "views": data["views"],
            "upload_time": data["upload_time"].strftime("%Y-%m-%d %H:%M:%S"),
            "size_bytes": data["size"],
            "size_kb": round(data["size"] / 1024, 1),
        }
    )

def trash_list(request: BaseHTTPRequestHandler):
    try:
        page = int(request.query.get("page", ["1"])[0])
    except ValueError:
        page = 1

    images, total, page, pages = db.get_deleted(page, config.PER_PAGE)
    request.send_json(
        {
            "items": [serialize_image(image) for image in images],
            "total": total,
            "page": page,
            "pages": pages,
            "per_page": config.PER_PAGE,
        }
    )


def restore_image(request: BaseHTTPRequestHandler):
    image_id = int(request.params["id"])
    filename = db.restore_image(image_id)

    if filename is None:
        logging.error(f"Відновлення: зображення з id {image_id} немає в кошику")
        request.send_json({"error": "Зображення немає в кошику"}, 404)
        return

    logging.info(f"Зображення {filename} (id {image_id}) відновлено з кошика")
    request.send_json({"success": True})

def purge_trash(request: BaseHTTPRequestHandler):
    deleted_records, orphaned = db.purge_deleted()

    deleted_files = 0
    for filename in orphaned:
        try:
            (config.IMAGES_DIR / filename).unlink()
        except FileNotFoundError:
            logging.warning(f"Очищення кошика: файл {filename} відсутній на диску")
        else:
            deleted_files += 1

    logging.info(
        f"Кошик очищено: видалено записів {deleted_records}, файлів {deleted_files}"
    )
    request.send_json(
        {
            "success": True,
            "deleted_records": deleted_records,
            "deleted_files": deleted_files,
        }
    )
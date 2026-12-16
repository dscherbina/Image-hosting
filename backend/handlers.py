import logging
from http.server import BaseHTTPRequestHandler

import config
import db
from multipart import parse_file
from validators import extract_extension, unique_name, validate

def health(request: BaseHTTPRequestHandler):
    request.send_json({"success": True})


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

    filename = unique_name(original_name)
    file_type = extract_extension(original_name)
    path = config.IMAGES_DIR / filename
    path.write_bytes(data)

    try:
        image_id = db.save_metadata(filename, original_name, len(data), file_type)
    except Exception:
        path.unlink(missing_ok=True)
        logging.exception(f"Не вдалося записати метадані для {filename}, файл видалено")
        request.send_json({"error": "Помилка бази даних, файл не збережено"}, 500)
        return

    logging.info(f"Зображення {filename} завантажено (оригінал: {original_name}, id: {image_id})")
    request.send_json(
        {
            "id": image_id,
            "filename": filename,
            "original_name": original_name,
            "url": f"/images/{filename}",
        },
        201,
    )
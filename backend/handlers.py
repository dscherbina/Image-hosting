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

def images_list(request: BaseHTTPRequestHandler):
    try:
        page = int(request.query.get("page", ["1"])[0])
    except ValueError:
        page = 1

    rows, total, page, pages = db.get_images_page(page, config.PER_PAGE)
    items = [
        {
            "id": row["id"],
            "filename": row["filename"],
            "original_name": row["original_name"],
            "size_kb": round(row["size"] / 1024, 1),
            "upload_time": row["upload_time"].strftime("%Y-%m-%d %H:%M:%S"),
            "file_type": row["file_type"],
            "url": f"/images/{row['filename']}",
        }
        for row in rows
    ]
    request.send_json(
        {
            "items": items,
            "total": total,
            "page": page,
            "pages": pages,
            "per_page": config.PER_PAGE,
        }
    )


def delete_image(request: BaseHTTPRequestHandler):
    image_id = int(request.params["id"])
    filename = db.delete_image(image_id)

    if filename is None:
        logging.error(f"Видалення: зображення з id {image_id} не знайдено")
        request.send_json({"error": "Зображення не знайдено"}, 404)
        return

    try:
        (config.IMAGES_DIR / filename).unlink()
    except FileNotFoundError:
        logging.warning(f"Видалення: файл {filename} (id {image_id}) відсутній на диску")
    else:
        logging.info(f"Зображення {filename} (id {image_id}) видалено")

    request.send_json({"success": True})
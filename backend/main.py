import json
import logging
import re
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlparse

import config
import handlers

ROUTES = [
    ("GET", r"/api/health", handlers.health),
    ("POST", r"/api/upload", handlers.upload),
    ("GET", r"/api/images", handlers.images_list),
    ("GET", r"/api/images/popular", handlers.popular_images),
    ("GET", r"/api/images/(?P<id>\d+)", handlers.image_info),
    ("GET", r"/api/images/(?P<id>\d+)/stats", handlers.image_stats),
    ("POST", r"/api/images/(?P<id>\d+)/restore", handlers.restore_image),
    ("DELETE", r"/api/images/(?P<id>\d+)", handlers.delete_image),
    ("GET", r"/api/trash", handlers.trash_list),
    ("GET", r"/api/stats", handlers.stats),
    ("DELETE", r"/api/trash", handlers.purge_trash),
]


class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        self.dispatch("GET")

    def do_POST(self):
        self.dispatch("POST")

    def do_DELETE(self):
        self.dispatch("DELETE")

    def dispatch(self, method: str):
        parsed = urlparse(self.path)
        self.query = parse_qs(parsed.query)

        for route_method, pattern, func in ROUTES:
            if route_method != method:
                continue
            match = re.fullmatch(pattern, parsed.path)
            if match:
                self.params = match.groupdict()
                self.run(func, method, parsed.path)
                return

        self.send_json({"error": f"Маршрут {method} {parsed.path} не знайдено"}, 404)

    def run(self, func, method: str, path: str):
        try:
            func(self)
        except Exception:
            logging.exception(f"Помилка в {method} {path}")
            self.send_json({"error": "Внутрішня помилка сервера"}, 500)

    def send_json(self, json_body: dict, status: int = 200):
        body = json.dumps(json_body, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)


class ActionFormatter(logging.Formatter):
    ACTIONS = {
        logging.INFO: "Успіх",
        logging.WARNING: "Попередження",
        logging.ERROR: "Помилка",
        logging.CRITICAL: "Помилка",
    }

    def format(self, record):
        record.action = self.ACTIONS.get(record.levelno, record.levelname)
        return super().format(record)


def setup_logging():
    config.LOGS_DIR.mkdir(parents=True, exist_ok=True)
    formatter = ActionFormatter(
        "[%(asctime)s] %(action)s: %(message)s",
        "%Y-%m-%d %H:%M:%S",
    )
    file_handler = logging.FileHandler(config.LOG_FILE, encoding="utf-8")
    stream_handler = logging.StreamHandler()
    file_handler.setFormatter(formatter)
    stream_handler.setFormatter(formatter)
    logging.basicConfig(level=logging.INFO, handlers=[file_handler, stream_handler])

def main():
    setup_logging()
    config.IMAGES_DIR.mkdir(parents=True, exist_ok=True)
    server = ThreadingHTTPServer((config.HOST, config.PORT), Handler)
    logging.info(f"Сервер запущено на {config.HOST}:{config.PORT}")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass


if __name__ == "__main__":
    main()
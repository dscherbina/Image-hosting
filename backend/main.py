import json
import logging
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlparse

import config
import handlers

ROUTES = {
    ("GET", "/api/health"): handlers.health,
    ("POST", "/api/upload"): handlers.upload,
}


class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        self.dispatch("GET")

    def do_POST(self):
        self.dispatch("POST")

    def dispatch(self, method: str):
        path = urlparse(self.path).path
        func = ROUTES.get((method, path))
        if func is None:
            self.send_json({"error": f"Маршрут {method} {path} не знайдено"}, 404)
            return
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


def setup_logging():
    config.LOGS_DIR.mkdir(parents=True, exist_ok=True)
    logging.basicConfig(
        level=logging.INFO,
        format="[%(asctime)s] %(levelname)s: %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S",
        handlers=[
            logging.FileHandler(config.LOG_FILE, encoding="utf-8"),
            logging.StreamHandler(),
        ],
    )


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
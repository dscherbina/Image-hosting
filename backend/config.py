import os
from pathlib import Path

from dotenv import load_dotenv

load_dotenv()

HOST = "0.0.0.0"
PORT = 8000

PROJECT_DIR = Path(__file__).resolve().parent.parent
IMAGES_DIR = Path(os.getenv("IMAGES_DIR", PROJECT_DIR / "images"))
LOGS_DIR = Path(os.getenv("LOGS_DIR", PROJECT_DIR / "logs"))
LOG_FILE = LOGS_DIR / "app.log"

MAX_FILE_SIZE = 5 * 1024 * 1024
ALLOWED_EXTENSIONS = {"jpg", "jpeg", "png", "gif"}

DB_NAME = os.getenv("POSTGRES_DB", "images_db")
DB_USER = os.getenv("POSTGRES_USER", "postgres")
DB_PASSWORD = os.getenv("POSTGRES_PASSWORD", "password")
DB_HOST = os.getenv("DB_HOST", "localhost")
DB_PORT = os.getenv("DB_PORT", "5432")

PER_PAGE = 10
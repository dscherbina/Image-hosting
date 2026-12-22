import subprocess
import sys
from datetime import datetime
from pathlib import Path

CONTAINER = "postgres_container"
BACKUP_DIR = Path(__file__).resolve().parent / "backups"

DUMP_COMMAND = 'pg_dump --clean --if-exists -U "$POSTGRES_USER" "$POSTGRES_DB"'
LOG_COMMAND = 'echo "[$(date "+%Y-%m-%d %H:%M:%S")] $1" >> /logs/app.log'


def write_log(message: str):
    subprocess.run(
        ["docker", "compose", "exec", "-T", "backend", "sh", "-c", LOG_COMMAND, "sh", message],
        capture_output=True,
    )


def main():
    BACKUP_DIR.mkdir(exist_ok=True)
    name = f"backup_{datetime.now():%Y-%m-%d_%H%M%S}.sql"
    path = BACKUP_DIR / name

    result = subprocess.run(
        ["docker", "exec", CONTAINER, "sh", "-c", DUMP_COMMAND],
        capture_output=True,
    )

    if result.returncode != 0:
        error = result.stderr.decode("utf-8", "replace").strip()
        print(f"Помилка: резервну копію не створено\n{error}")
        write_log(f"Помилка: резервну копію не створено ({error})")
        sys.exit(1)

    path.write_bytes(result.stdout)
    print(f"Резервну копію створено: {path}")
    write_log(f"Успіх: резервну копію {name} створено ({len(result.stdout)} байт)")


if __name__ == "__main__":
    main()
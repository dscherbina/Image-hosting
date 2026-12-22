import subprocess
import sys
from pathlib import Path

CONTAINER = "postgres_container"
RESTORE_COMMAND = 'psql -v ON_ERROR_STOP=1 -U "$POSTGRES_USER" -d "$POSTGRES_DB"'
LOG_COMMAND = 'echo "[$(date "+%Y-%m-%d %H:%M:%S")] $1" >> /logs/app.log'


def write_log(message: str):
    subprocess.run(
        ["docker", "compose", "exec", "-T", "backend", "sh", "-c", LOG_COMMAND, "sh", message],
        capture_output=True,
    )


def main():
    if len(sys.argv) != 2:
        print("Використання: python restore.py backups/backup_2026-12-21_153000.sql")
        sys.exit(1)

    path = Path(sys.argv[1])
    if not path.is_file():
        print(f"Файл {path} не знайдено")
        sys.exit(1)

    with path.open("rb") as dump:
        result = subprocess.run(
            ["docker", "exec", "-i", CONTAINER, "sh", "-c", RESTORE_COMMAND],
            stdin=dump,
            capture_output=True,
        )

    if result.returncode != 0:
        error = result.stderr.decode("utf-8", "replace").strip()
        print(f"Помилка відновлення\n{error}")
        write_log(f"Помилка: не вдалося відновити базу з {path.name}")
        sys.exit(1)

    print(f"Базу відновлено з {path}")
    write_log(f"Успіх: базу відновлено з {path.name}")


if __name__ == "__main__":
    main()
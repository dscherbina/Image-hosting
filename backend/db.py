import psycopg

import config


def get_connection():
    return psycopg.connect(
        dbname=config.DB_NAME,
        user=config.DB_USER,
        password=config.DB_PASSWORD,
        host=config.DB_HOST,
        port=config.DB_PORT,
    )

def lock_hash(conn, image_hash: str):
    conn.execute("SELECT pg_advisory_xact_lock(hashtextextended(%s, 0))", (image_hash,))

def save_metadata(conn, filename: str, original_name: str, size: int, file_type: str, image_hash: str) -> int:
    query = """
        INSERT INTO images (filename, original_name, size, file_type, image_hash)
        VALUES (%s, %s, %s, %s, %s)
        RETURNING id
    """
    row = conn.execute(
        query, (filename, original_name, size, file_type, image_hash)
    ).fetchone()
    return row[0]

def get_images_page(page: int, per_page: int):
    query = """
        SELECT id, filename, original_name, size, upload_time, file_type
        FROM images
        ORDER BY upload_time DESC, id DESC
        LIMIT %s OFFSET %s
    """
    with get_connection() as conn:
        total = conn.execute("SELECT COUNT(*) FROM images").fetchone()[0]
        pages = max(1, -(-total // per_page))
        page = min(max(page, 1), pages)
        rows = conn.execute(query, (per_page, (page - 1) * per_page)).fetchall()

    items = [
        {
            "id": row[0],
            "filename": row[1],
            "original_name": row[2],
            "size": row[3],
            "upload_time": row[4],
            "file_type": row[5],
        }
        for row in rows
    ]
    return items, total, page, pages


def delete_image(image_id: int) -> tuple[str, bool] | None:
    with get_connection() as conn:
        found = conn.execute(
            "SELECT image_hash FROM images WHERE id = %s", (image_id,)
        ).fetchone()
        if found is None:
            return None
        if found[0]:
            lock_hash(conn, found[0])
        row = conn.execute(
            "DELETE FROM images WHERE id = %s RETURNING filename", (image_id,)
        ).fetchone()
        if row is None:
            return None
        remaining = conn.execute(
            "SELECT COUNT(*) FROM images WHERE filename = %s", (row[0],)
        ).fetchone()[0]
    return row[0], remaining == 0

def find_filename_by_hash(conn, image_hash: str) -> str | None:
    row = conn.execute("SELECT filename FROM images WHERE image_hash = %s LIMIT 1", (image_hash,)).fetchone()
    return row[0] if row else None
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

def escape_like(value: str) -> str:
    return value.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")


def build_where(filters: dict) -> tuple[str, list]:
    conditions = ["deleted_at IS NULL"]
    params = []

    if filters.get("search"):
        conditions.append("original_name ILIKE %s")
        params.append(f"%{escape_like(filters['search'])}%")
    if filters.get("file_type"):
        conditions.append("file_type = %s")
        params.append(filters["file_type"])
    if filters.get("date_from"):
        conditions.append("upload_time >= %s")
        params.append(filters["date_from"])
    if filters.get("date_to"):
        conditions.append("upload_time <= %s")
        params.append(filters["date_to"])

    return " WHERE " + " AND ".join(conditions), params


def search_images(filters: dict, page: int, per_page: int):
    where, params = build_where(filters)

    with get_connection() as conn:
        total = conn.execute(f"SELECT COUNT(*) FROM images{where}", params).fetchone()[0]
        pages = max(1, -(-total // per_page))
        page = min(max(page, 1), pages)
        query = (
            f"SELECT {IMAGE_COLUMNS} FROM images{where} "
            "ORDER BY upload_time DESC, id DESC LIMIT %s OFFSET %s"
        )
        rows = conn.execute(query, params + [per_page, (page - 1) * per_page]).fetchall()

    return [image_from_row(row) for row in rows], total, page, pages

def soft_delete(image_id: int) -> str | None:
    query = (
        "UPDATE images SET deleted_at = NOW() "
        "WHERE id = %s AND deleted_at IS NULL RETURNING filename"
    )
    with get_connection() as conn:
        row = conn.execute(query, (image_id,)).fetchone()
    return row[0] if row else None


def restore_image(image_id: int) -> str | None:
    query = (
        "UPDATE images SET deleted_at = NULL "
        "WHERE id = %s AND deleted_at IS NOT NULL RETURNING filename"
    )
    with get_connection() as conn:
        row = conn.execute(query, (image_id,)).fetchone()
    return row[0] if row else None


def get_deleted(page: int, per_page: int):
    with get_connection() as conn:
        total = conn.execute(
            "SELECT COUNT(*) FROM images WHERE deleted_at IS NOT NULL"
        ).fetchone()[0]
        pages = max(1, -(-total // per_page))
        page = min(max(page, 1), pages)
        query = (
            f"SELECT {IMAGE_COLUMNS} FROM images WHERE deleted_at IS NOT NULL "
            "ORDER BY deleted_at DESC, id DESC LIMIT %s OFFSET %s"
        )
        rows = conn.execute(query, (per_page, (page - 1) * per_page)).fetchall()

    return [image_from_row(row) for row in rows], total, page, pages

def find_filename_by_hash(conn, image_hash: str) -> str | None:
    row = conn.execute("SELECT filename FROM images WHERE image_hash = %s LIMIT 1", (image_hash,)).fetchone()
    return row[0] if row else None

IMAGE_COLUMNS = "id, filename, original_name, size, upload_time, file_type, views, deleted_at"


def image_from_row(row) -> dict:
    return {
        "id": row[0],
        "filename": row[1],
        "original_name": row[2],
        "size": row[3],
        "upload_time": row[4],
        "file_type": row[5],
        "views": row[6],
        "deleted_at": row[7],
    }


def increment_views(image_id: int) -> dict | None:
    query = (
        "UPDATE images SET views = views + 1 "
        f"WHERE id = %s AND deleted_at IS NULL RETURNING {IMAGE_COLUMNS}"
    )
    with get_connection() as conn:
        row = conn.execute(query, (image_id,)).fetchone()
    return image_from_row(row) if row else None


def get_popular(limit: int) -> list[dict]:
    query = (
        f"SELECT {IMAGE_COLUMNS} FROM images WHERE deleted_at IS NULL "
        "ORDER BY views DESC, id DESC LIMIT %s"
    )
    with get_connection() as conn:
        rows = conn.execute(query, (limit,)).fetchall()
    return [image_from_row(row) for row in rows]


def get_stats() -> dict:
    query = """
        SELECT file_type, COUNT(*), COALESCE(SUM(size), 0)
        FROM images
        WHERE deleted_at IS NULL
        GROUP BY file_type
        ORDER BY file_type
    """
    with get_connection() as conn:
        rows = conn.execute(query).fetchall()

    by_type = [{"file_type": row[0], "count": row[1], "size": row[2]} for row in rows]
    return {
        "total_files": sum(item["count"] for item in by_type),
        "total_size": sum(item["size"] for item in by_type),
        "by_type": by_type,
    }


def get_image_stats(image_id: int) -> dict | None:
    query = "SELECT views, upload_time, size FROM images WHERE id = %s AND deleted_at IS NULL"
    with get_connection() as conn:
        row = conn.execute(query, (image_id,)).fetchone()
    if row is None:
        return None
    return {"views": row[0], "upload_time": row[1], "size": row[2]}

def purge_deleted() -> tuple[int, list[str]]:
    with get_connection() as conn:
        hashes = conn.execute(
            "SELECT DISTINCT image_hash FROM images "
            "WHERE deleted_at IS NOT NULL AND image_hash IS NOT NULL "
            "ORDER BY image_hash"
        ).fetchall()
        for row in hashes:
            lock_hash(conn, row[0])

        rows = conn.execute(
            "DELETE FROM images WHERE deleted_at IS NOT NULL RETURNING filename"
        ).fetchall()
        filenames = sorted({row[0] for row in rows})

        still_used = set()
        if filenames:
            used = conn.execute(
                "SELECT DISTINCT filename FROM images WHERE filename = ANY(%s)",
                (filenames,),
            ).fetchall()
            still_used = {row[0] for row in used}

    orphaned = [name for name in filenames if name not in still_used]
    return len(rows), orphaned
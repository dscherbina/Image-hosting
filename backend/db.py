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


def save_metadata(filename: str, original_name: str, size: int, file_type: str) -> int:
    query = """
        INSERT INTO images (filename, original_name, size, file_type)
        VALUES (%s, %s, %s, %s)
        RETURNING id
    """
    with get_connection() as conn:
        row = conn.execute(query, (filename, original_name, size, file_type)).fetchone()
    return row[0]
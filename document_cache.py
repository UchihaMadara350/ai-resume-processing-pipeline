import hashlib
import json
import sqlite3
from pathlib import Path
from datetime import datetime, timezone


DB_PATH = Path("data/documents.db")


def _get_connection():
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)

    connection = sqlite3.connect(DB_PATH)

    connection.execute("""
        CREATE TABLE IF NOT EXISTS documents (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            sha256 TEXT UNIQUE NOT NULL,
            source_url TEXT,
            filename TEXT,
            file_size INTEGER NOT NULL,
            status TEXT NOT NULL,
            result_json TEXT,
            created_at TEXT NOT NULL,
            processed_at TEXT
        )
    """)

    connection.commit()

    return connection


def calculate_sha256(file_bytes):
    return hashlib.sha256(file_bytes).hexdigest()


def get_document_by_hash(sha256):
    connection = _get_connection()

    try:
        row = connection.execute(
            """
            SELECT
                id,
                sha256,
                source_url,
                filename,
                file_size,
                status,
                result_json,
                created_at,
                processed_at
            FROM documents
            WHERE sha256 = ?
            """,
            (sha256,),
        ).fetchone()

        if row is None:
            return None

        return {
            "id": row[0],
            "sha256": row[1],
            "source_url": row[2],
            "filename": row[3],
            "file_size": row[4],
            "status": row[5],
            "result_json": json.loads(row[6]) if row[6] else None,
            "created_at": row[7],
            "processed_at": row[8],
        }

    finally:
        connection.close()


def save_document(
    file_bytes,
    source_url=None,
    filename=None,
    status="processed",
    result=None,
):
    sha256 = calculate_sha256(file_bytes)
    now = datetime.now(timezone.utc).isoformat()

    connection = _get_connection()

    try:
        connection.execute(
            """
            INSERT INTO documents (
                sha256,
                source_url,
                filename,
                file_size,
                status,
                result_json,
                created_at,
                processed_at
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT(sha256) DO UPDATE SET
                source_url = excluded.source_url,
                filename = excluded.filename,
                file_size = excluded.file_size,
                status = excluded.status,
                result_json = excluded.result_json,
                processed_at = excluded.processed_at
            """,
            (
                sha256,
                source_url,
                filename,
                len(file_bytes),
                status,
                json.dumps(result) if result is not None else None,
                now,
                now if status == "processed" else None,
            ),
        )

        connection.commit()

    finally:
        connection.close()

    return sha256

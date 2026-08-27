import sqlite3
from datetime import datetime, timezone
from pathlib import Path


DB_PATH = Path("data/documents.db")


def _get_connection():
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)

    connection = sqlite3.connect(DB_PATH)

    connection.execute("""
        CREATE TABLE IF NOT EXISTS candidate_jobs (
            candidate_id INTEGER PRIMARY KEY,
            document_hash TEXT,
            filename TEXT,
            status TEXT NOT NULL,
            reason TEXT,
            last_error TEXT,
            created_at TEXT NOT NULL,
            updated_at TEXT NOT NULL,
            processed_at TEXT,
            uploaded_at TEXT
        )
    """)

    connection.commit()
    return connection


def set_job_status(
    candidate_id,
    status,
    document_hash=None,
    filename=None,
    reason=None,
    last_error=None,
):
    now = datetime.now(timezone.utc).isoformat()

    connection = _get_connection()

    try:
        connection.execute(
            """
            INSERT INTO candidate_jobs (
                candidate_id,
                document_hash,
                filename,
                status,
                reason,
                last_error,
                created_at,
                updated_at,
                processed_at,
                uploaded_at
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT(candidate_id) DO UPDATE SET
                document_hash = COALESCE(
                    excluded.document_hash,
                    candidate_jobs.document_hash
                ),
                filename = COALESCE(
                    excluded.filename,
                    candidate_jobs.filename
                ),
                status = excluded.status,
                reason = excluded.reason,
                last_error = excluded.last_error,
                updated_at = excluded.updated_at,
                processed_at = CASE
                    WHEN excluded.status = 'processed'
                    THEN excluded.updated_at
                    ELSE candidate_jobs.processed_at
                END,
                uploaded_at = CASE
                    WHEN excluded.status = 'uploaded'
                    THEN excluded.updated_at
                    ELSE candidate_jobs.uploaded_at
                END
            """,
            (
                candidate_id,
                document_hash,
                filename,
                status,
                reason,
                last_error,
                now,
                now,
                now if status == "processed" else None,
                now if status == "uploaded" else None,
            ),
        )

        connection.commit()

    finally:
        connection.close()


def get_job_status(candidate_id):
    connection = _get_connection()

    try:
        row = connection.execute(
            """
            SELECT
                candidate_id,
                document_hash,
                filename,
                status,
                reason,
                last_error,
                created_at,
                updated_at,
                processed_at,
                uploaded_at
            FROM candidate_jobs
            WHERE candidate_id = ?
            """,
            (candidate_id,),
        ).fetchone()

        if row is None:
            return None

        return {
            "candidate_id": row[0],
            "document_hash": row[1],
            "filename": row[2],
            "status": row[3],
            "reason": row[4],
            "last_error": row[5],
            "created_at": row[6],
            "updated_at": row[7],
            "processed_at": row[8],
            "uploaded_at": row[9],
        }

    finally:
        connection.close()


def list_job_statuses():
    connection = _get_connection()

    try:
        rows = connection.execute(
            """
            SELECT
                candidate_id,
                document_hash,
                filename,
                status,
                reason,
                last_error,
                created_at,
                updated_at,
                processed_at,
                uploaded_at
            FROM candidate_jobs
            ORDER BY candidate_id
            """
        ).fetchall()

        return [
            {
                "candidate_id": row[0],
                "document_hash": row[1],
                "filename": row[2],
                "status": row[3],
                "reason": row[4],
                "last_error": row[5],
                "created_at": row[6],
                "updated_at": row[7],
                "processed_at": row[8],
                "uploaded_at": row[9],
            }
            for row in rows
        ]

    finally:
        connection.close()

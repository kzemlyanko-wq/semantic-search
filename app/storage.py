import json
import sqlite3
from datetime import datetime, timezone
from typing import Dict, List

from app.config import get_data_dir, get_database_path


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def _connect() -> sqlite3.Connection:
    db_path = get_database_path()
    db_path.parent.mkdir(parents=True, exist_ok=True)
    connection = sqlite3.connect(db_path)
    connection.row_factory = sqlite3.Row
    return connection


def _row_to_document(row: sqlite3.Row) -> Dict:
    return {
        "id": row["id"],
        "title": row["title"],
        "content": row["content"],
        "embedding": json.loads(row["embedding"] or "[]"),
        "source": row["source"],
        "source_filename": row["source_filename"],
        "created_at": row["created_at"],
        "updated_at": row["updated_at"],
    }


def _row_to_chunk(row: sqlite3.Row) -> Dict:
    return {
        "id": row["id"],
        "document_id": row["document_id"],
        "chunk_index": row["chunk_index"],
        "content": row["content"],
        "embedding": json.loads(row["embedding"] or "[]"),
    }


def ensure_storage() -> None:
    get_data_dir().mkdir(parents=True, exist_ok=True)
    with _connect() as connection:
        connection.execute(
            """
            CREATE TABLE IF NOT EXISTS documents (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                title TEXT NOT NULL,
                content TEXT NOT NULL,
                embedding TEXT NOT NULL DEFAULT '[]',
                source TEXT NOT NULL DEFAULT 'manual',
                source_filename TEXT,
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL
            )
            """
        )
        connection.execute(
            """
            CREATE TABLE IF NOT EXISTS document_chunks (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                document_id INTEGER NOT NULL,
                chunk_index INTEGER NOT NULL,
                content TEXT NOT NULL,
                embedding TEXT NOT NULL DEFAULT '[]',
                FOREIGN KEY(document_id) REFERENCES documents(id)
            )
            """
        )
        columns = {
            row["name"]
            for row in connection.execute("PRAGMA table_info(documents)").fetchall()
        }
        if "source" not in columns:
            connection.execute("ALTER TABLE documents ADD COLUMN source TEXT NOT NULL DEFAULT 'manual'")
        if "source_filename" not in columns:
            connection.execute("ALTER TABLE documents ADD COLUMN source_filename TEXT")
        connection.execute(
            """
            CREATE INDEX IF NOT EXISTS idx_document_chunks_document_id
            ON document_chunks(document_id, chunk_index)
            """
        )
        connection.commit()


def load_documents(sort_by: str = "id", sort_order: str = "asc", include_chunks: bool = False) -> List[Dict]:
    ensure_storage()
    allowed_sort_fields = {
        "id": "id",
        "title": "LOWER(title)",
        "created_at": "created_at",
        "updated_at": "updated_at",
    }
    order_by = allowed_sort_fields.get(sort_by, "id")
    direction = "DESC" if sort_order.lower() == "desc" else "ASC"

    with _connect() as connection:
        rows = connection.execute(
            f"""
            SELECT id, title, content, embedding, source, source_filename, created_at, updated_at
            FROM documents
            ORDER BY {order_by} {direction}, id ASC
            """
        ).fetchall()
        documents = [_row_to_document(row) for row in rows]
        if include_chunks and documents:
            document_map = {document["id"]: document for document in documents}
            for document in documents:
                document["chunks"] = []

            chunk_rows = connection.execute(
                """
                SELECT id, document_id, chunk_index, content, embedding
                FROM document_chunks
                ORDER BY document_id ASC, chunk_index ASC
                """
            ).fetchall()
            for row in chunk_rows:
                chunk = _row_to_chunk(row)
                document = document_map.get(chunk["document_id"])
                if document is not None:
                    document["chunks"].append(chunk)
    return documents


def get_document(document_id: int) -> Dict | None:
    ensure_storage()
    with _connect() as connection:
        row = connection.execute(
            """
            SELECT id, title, content, embedding, source, source_filename, created_at, updated_at
            FROM documents
            WHERE id = ?
            """,
            (document_id,),
        ).fetchone()
    return _row_to_document(row) if row else None


def save_documents(documents: List[Dict]) -> None:
    ensure_storage()
    with _connect() as connection:
        connection.execute("DELETE FROM document_chunks")
        connection.execute("DELETE FROM documents")
        for document in documents:
            created_at = document.get("created_at") or _now_iso()
            updated_at = document.get("updated_at") or created_at
            connection.execute(
                """
                INSERT INTO documents (id, title, content, embedding, source, source_filename, created_at, updated_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    document.get("id"),
                    document["title"].strip(),
                    document["content"].strip(),
                    json.dumps(document.get("embedding", []), ensure_ascii=False),
                    document.get("source", "manual"),
                    document.get("source_filename"),
                    created_at,
                    updated_at,
                ),
            )
        connection.commit()


def add_document(
    title: str,
    content: str,
    embedding: List[float] | None = None,
    source: str = "manual",
    source_filename: str | None = None,
) -> Dict:
    ensure_storage()
    timestamp = _now_iso()
    with _connect() as connection:
        cursor = connection.execute(
            """
            INSERT INTO documents (title, content, embedding, source, source_filename, created_at, updated_at)
            VALUES (?, ?, ?, ?, ?, ?, ?)
            """,
            (
                title.strip(),
                content.strip(),
                json.dumps(embedding or [], ensure_ascii=False),
                source,
                source_filename,
                timestamp,
                timestamp,
            ),
        )
        connection.commit()
        document_id = int(cursor.lastrowid)
    document = get_document(document_id)
    if document is None:
        raise RuntimeError("Saved document could not be loaded")
    return document


def update_document(
    document_id: int,
    title: str,
    content: str,
    embedding: List[float] | None = None,
) -> Dict | None:
    ensure_storage()
    existing = get_document(document_id)
    if existing is None:
        return None

    with _connect() as connection:
        connection.execute(
            """
            UPDATE documents
            SET title = ?, content = ?, embedding = ?, updated_at = ?
            WHERE id = ?
            """,
            (
                title.strip(),
                content.strip(),
                json.dumps(embedding or [], ensure_ascii=False),
                _now_iso(),
                document_id,
            ),
        )
        connection.commit()
    return get_document(document_id)


def update_document_embedding(document_id: int, embedding: List[float]) -> None:
    ensure_storage()
    with _connect() as connection:
        connection.execute(
            "UPDATE documents SET embedding = ?, updated_at = ? WHERE id = ?",
            (json.dumps(embedding, ensure_ascii=False), _now_iso(), document_id),
        )
        connection.commit()


def replace_document_chunks(document_id: int, chunks: List[Dict]) -> None:
    ensure_storage()
    with _connect() as connection:
        connection.execute("DELETE FROM document_chunks WHERE document_id = ?", (document_id,))
        for index, chunk in enumerate(chunks):
            connection.execute(
                """
                INSERT INTO document_chunks (document_id, chunk_index, content, embedding)
                VALUES (?, ?, ?, ?)
                """,
                (
                    document_id,
                    chunk.get("chunk_index", index),
                    chunk["content"].strip(),
                    json.dumps(chunk.get("embedding", []), ensure_ascii=False),
                ),
            )
        connection.commit()


def delete_document(document_id: int) -> bool:
    ensure_storage()
    with _connect() as connection:
        connection.execute("DELETE FROM document_chunks WHERE document_id = ?", (document_id,))
        cursor = connection.execute("DELETE FROM documents WHERE id = ?", (document_id,))
        connection.commit()
    return cursor.rowcount > 0


def count_documents() -> int:
    ensure_storage()
    with _connect() as connection:
        row = connection.execute("SELECT COUNT(*) AS count FROM documents").fetchone()
    return int(row["count"])


def count_document_chunks() -> int:
    ensure_storage()
    with _connect() as connection:
        row = connection.execute("SELECT COUNT(*) AS count FROM document_chunks").fetchone()
    return int(row["count"])

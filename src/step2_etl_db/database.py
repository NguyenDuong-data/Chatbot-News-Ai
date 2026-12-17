"""Bước 2b (Database): Quản lý cơ sở dữ liệu SQLite (sources, articles, run_logs)."""

import json
import re
import sqlite3
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from src import config


def get_connection(db_path: Path = config.DB_PATH) -> sqlite3.Connection:
    """Mở kết nối SQLite (tự tạo thư mục chứa file .db nếu chưa tồn tại)."""
    db_path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(db_path)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON;")
    return conn


def init_db(db_path: Path = config.DB_PATH) -> None:
    """Tạo 3 bảng cốt lõi: sources, articles và run_logs."""
    with get_connection(db_path) as conn:
        conn.executescript(
            """
            CREATE TABLE IF NOT EXISTS sources (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT NOT NULL UNIQUE,
                type TEXT NOT NULL,
                url TEXT DEFAULT '',
                is_active INTEGER NOT NULL DEFAULT 1
            );

            CREATE TABLE IF NOT EXISTS articles (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                source_id INTEGER NOT NULL,
                source_name TEXT NOT NULL,
                title TEXT NOT NULL,
                url TEXT NOT NULL UNIQUE,
                content TEXT NOT NULL,
                category TEXT NOT NULL,
                published_at TEXT DEFAULT '',
                fetched_at TEXT NOT NULL,
                content_hash TEXT NOT NULL,
                indexed_hash TEXT NOT NULL DEFAULT '',
                metadata_json TEXT DEFAULT '{}',
                FOREIGN KEY (source_id) REFERENCES sources(id)
            );

            CREATE INDEX IF NOT EXISTS idx_articles_category ON articles(category);
            CREATE INDEX IF NOT EXISTS idx_articles_published_at ON articles(published_at);
            CREATE INDEX IF NOT EXISTS idx_articles_content_hash ON articles(content_hash);

            CREATE VIRTUAL TABLE IF NOT EXISTS articles_fts USING fts5(
                title,
                content,
                content='articles',
                content_rowid='id'
            );

            CREATE TRIGGER IF NOT EXISTS articles_ai AFTER INSERT ON articles BEGIN
                INSERT INTO articles_fts(rowid, title, content)
                VALUES (new.id, new.title, new.content);
            END;

            CREATE TRIGGER IF NOT EXISTS articles_ad AFTER DELETE ON articles BEGIN
                INSERT INTO articles_fts(articles_fts, rowid, title, content)
                VALUES ('delete', old.id, old.title, old.content);
            END;

            CREATE TRIGGER IF NOT EXISTS articles_au AFTER UPDATE ON articles BEGIN
                INSERT INTO articles_fts(articles_fts, rowid, title, content)
                VALUES ('delete', old.id, old.title, old.content);
                INSERT INTO articles_fts(rowid, title, content)
                VALUES (new.id, new.title, new.content);
            END;

            CREATE TABLE IF NOT EXISTS run_logs (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                run_at TEXT NOT NULL,
                status TEXT NOT NULL,
                items_fetched INTEGER NOT NULL DEFAULT 0,
                items_inserted INTEGER NOT NULL DEFAULT 0,
                items_updated INTEGER NOT NULL DEFAULT 0,
                items_skipped INTEGER NOT NULL DEFAULT 0,
                error_message TEXT DEFAULT ''
            );

            CREATE TABLE IF NOT EXISTS failed_tasks (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                source_name TEXT NOT NULL,
                source_type TEXT NOT NULL,
                target_url TEXT NOT NULL,
                error_message TEXT NOT NULL,
                retry_count INTEGER NOT NULL DEFAULT 0,
                status TEXT NOT NULL DEFAULT 'pending',
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL
            );

            CREATE INDEX IF NOT EXISTS idx_failed_tasks_status ON failed_tasks(status);
            """
        )

        # Nâng cấp an toàn cho DB cũ chưa có cột indexed_hash
        cols = {
            row["name"]
            for row in conn.execute("PRAGMA table_info(articles)").fetchall()
        }
        if "indexed_hash" not in cols:
            conn.execute(
                "ALTER TABLE articles ADD COLUMN indexed_hash TEXT NOT NULL DEFAULT ''"
            )

        # Đồng bộ FTS5 lần đầu nếu bảng articles đã có sẵn dữ liệu trước khi tạo FTS5
        # (với external-content FTS5, phải kiểm tra bảng shadow articles_fts_docsize)
        article_count = int(conn.execute("SELECT COUNT(*) FROM articles").fetchone()[0])
        fts_indexed_count = int(
            conn.execute("SELECT COUNT(*) FROM articles_fts_docsize").fetchone()[0]
        )
        if article_count > 0 and fts_indexed_count == 0:
            conn.execute("INSERT INTO articles_fts(articles_fts) VALUES('rebuild')")


def upsert_source(
    conn: sqlite3.Connection,
    name: str,
    source_type: str,
    url: str = "",
) -> int:
    """Thêm nguồn mới nếu chưa có và trả về source_id."""
    conn.execute(
        """
        INSERT INTO sources (name, type, url)
        VALUES (?, ?, ?)
        ON CONFLICT(name) DO UPDATE SET type = excluded.type
        """,
        (name, source_type, url),
    )
    row = conn.execute("SELECT id FROM sources WHERE name = ?", (name,)).fetchone()
    return int(row["id"])


def save_articles(
    articles: list[dict[str, Any]],
    db_path: Path = config.DB_PATH,
) -> dict[str, int]:
    """Lưu danh sách bài viết sạch vào SQLite, tự động chống trùng và cập nhật khi có sửa đổi."""
    stats = {"inserted": 0, "updated": 0, "skipped": 0}

    with get_connection(db_path) as conn:
        for item in articles:
            metadata = item.get("metadata") or {}
            source_url = str(metadata.get("feed_url") or metadata.get("repo") or "")
            source_id = upsert_source(
                conn, item["source_name"], item["source_type"], source_url
            )

            existing_by_url = conn.execute(
                "SELECT id, content_hash FROM articles WHERE url = ?",
                (item["url"],),
            ).fetchone()

            if existing_by_url:
                if existing_by_url["content_hash"] == item["content_hash"]:
                    stats["skipped"] += 1
                    continue

                conn.execute(
                    """
                    UPDATE articles
                    SET title = ?, content = ?, category = ?, published_at = ?,
                        fetched_at = ?, content_hash = ?, metadata_json = ?
                    WHERE id = ?
                    """,
                    (
                        item["title"],
                        item["content"],
                        item["category"],
                        item["published_at"],
                        item["fetched_at"],
                        item["content_hash"],
                        json.dumps(metadata, ensure_ascii=False),
                        existing_by_url["id"],
                    ),
                )
                stats["updated"] += 1
                continue

            # Tránh lưu bài trùng nội dung dù khác URL
            existing_by_hash = conn.execute(
                "SELECT id FROM articles WHERE content_hash = ?",
                (item["content_hash"],),
            ).fetchone()
            if existing_by_hash:
                stats["skipped"] += 1
                continue

            conn.execute(
                """
                INSERT INTO articles (
                    source_id, source_name, title, url, content, category,
                    published_at, fetched_at, content_hash, metadata_json
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    source_id,
                    item["source_name"],
                    item["title"],
                    item["url"],
                    item["content"],
                    item["category"],
                    item["published_at"],
                    item["fetched_at"],
                    item["content_hash"],
                    json.dumps(metadata, ensure_ascii=False),
                ),
            )
            stats["inserted"] += 1

    return stats


def log_run(
    status: str,
    items_fetched: int,
    stats: dict[str, int],
    error_message: str = "",
    db_path: Path = config.DB_PATH,
) -> None:
    """Ghi nhật ký một lần chạy pipeline vào bảng run_logs."""
    run_at = datetime.now(UTC).isoformat()
    with get_connection(db_path) as conn:
        conn.execute(
            """
            INSERT INTO run_logs (
                run_at, status, items_fetched, items_inserted,
                items_updated, items_skipped, error_message
            )
            VALUES (?, ?, ?, ?, ?, ?, ?)
            """,
            (
                run_at,
                status,
                items_fetched,
                stats.get("inserted", 0),
                stats.get("updated", 0),
                stats.get("skipped", 0),
                error_message,
            ),
        )


def query_articles(
    limit: int = 10,
    keyword: str | None = None,
    category: str | None = None,
    db_path: Path = config.DB_PATH,
) -> list[dict[str, Any]]:
    """Truy vấn nhanh danh sách bài viết trong SQLite bằng SQL."""
    clauses: list[str] = []
    params: list[Any] = []

    if keyword:
        clauses.append("(title LIKE ? OR content LIKE ?)")
        like_term = f"%{keyword}%"
        params.extend([like_term, like_term])
    if category:
        clauses.append("category = ?")
        params.append(category)

    where_sql = f"WHERE {' AND '.join(clauses)}" if clauses else ""
    sql = f"""
        SELECT id, source_name, category, title, url, published_at,
               content, LENGTH(content) AS content_len,
               SUBSTR(content, 1, 140) AS preview
        FROM articles
        {where_sql}
        ORDER BY published_at DESC, id DESC
        LIMIT ?
    """
    params.append(limit)

    with get_connection(db_path) as conn:
        rows = conn.execute(sql, params).fetchall()
        return [dict(row) for row in rows]


def fts_search(
    query: str,
    limit: int = 4,
    category: str | None = None,
    db_path: Path = config.DB_PATH,
) -> list[dict[str, Any]]:
    """Tìm kiếm từ khóa tốc độ cao bằng SQLite FTS5 + xếp hạng BM25 (ưu tiên tiêu đề)."""
    tokens = [t for t in re.findall(r"[a-zA-Z0-9_.\-]+", query) if len(t) >= 2]
    if not tokens:
        return []

    # Bọc từng từ khóa trong ngoặc kép để tránh lỗi cú pháp FTS5 với dấu chấm/gạch ngang
    fts_query = " OR ".join(f'"{tok}"' for tok in tokens)
    params: list[Any] = [fts_query]
    category_sql = ""
    if category:
        category_sql = "AND a.category = ?"
        params.append(category)
    params.append(limit)

    sql = f"""
        SELECT a.id, a.source_name, a.category, a.title, a.url, a.content,
               a.published_at, bm25(articles_fts, 3.0, 1.0) AS bm25_rank
        FROM articles_fts
        JOIN articles a ON a.id = articles_fts.rowid
        WHERE articles_fts MATCH ?
        {category_sql}
        ORDER BY bm25_rank ASC
        LIMIT ?
    """

    with get_connection(db_path) as conn:
        rows = conn.execute(sql, params).fetchall()
        return [dict(row) for row in rows]


def get_recent_runs(
    limit: int = 20,
    db_path: Path = config.DB_PATH,
) -> list[dict[str, Any]]:
    """Lấy lịch sử các lần chạy pipeline gần nhất để hiển thị trên Web UI."""
    with get_connection(db_path) as conn:
        rows = conn.execute(
            """
            SELECT id, run_at, status, items_fetched, items_inserted,
                   items_updated, items_skipped, error_message
            FROM run_logs
            ORDER BY id DESC
            LIMIT ?
            """,
            (limit,),
        ).fetchall()
        return [dict(row) for row in rows]


def get_all_failed_tasks(
    limit: int = 30,
    db_path: Path = config.DB_PATH,
) -> list[dict[str, Any]]:
    """Lấy danh sách tác vụ lỗi gần nhất (gồm cả pending, resolved, failed)."""
    with get_connection(db_path) as conn:
        rows = conn.execute(
            """
            SELECT id, source_name, source_type, target_url, error_message,
                   retry_count, status, updated_at
            FROM failed_tasks
            ORDER BY id DESC
            LIMIT ?
            """,
            (limit,),
        ).fetchall()
        return [dict(row) for row in rows]


def record_failed_task(
    source_name: str,
    source_type: str,
    target_url: str,
    error_message: str,
    db_path: Path = config.DB_PATH,
) -> None:
    """Lưu hoặc cập nhật một tác vụ lỗi vào bảng failed_tasks để chạy lại sau."""
    now = datetime.now(UTC).isoformat()
    with get_connection(db_path) as conn:
        existing = conn.execute(
            """
            SELECT id, retry_count FROM failed_tasks
            WHERE target_url = ? AND status = 'pending'
            """,
            (target_url,),
        ).fetchone()

        if existing:
            conn.execute(
                """
                UPDATE failed_tasks
                SET error_message = ?, updated_at = ?
                WHERE id = ?
                """,
                (error_message, now, existing["id"]),
            )
            return

        conn.execute(
            """
            INSERT INTO failed_tasks (
                source_name, source_type, target_url, error_message,
                retry_count, status, created_at, updated_at
            )
            VALUES (?, ?, ?, ?, 0, 'pending', ?, ?)
            """,
            (source_name, source_type, target_url, error_message, now, now),
        )


def get_pending_failed_tasks(
    max_retries: int = config.MAX_RETRY_COUNT,
    db_path: Path = config.DB_PATH,
) -> list[dict[str, Any]]:
    """Lấy danh sách các tác vụ lỗi đang chờ chạy lại (chưa vượt quá số lần thử)."""
    with get_connection(db_path) as conn:
        rows = conn.execute(
            """
            SELECT id, source_name, source_type, target_url, error_message, retry_count
            FROM failed_tasks
            WHERE status = 'pending' AND retry_count < ?
            ORDER BY id ASC
            """,
            (max_retries,),
        ).fetchall()
        return [dict(row) for row in rows]


def mark_failed_task_resolved(task_id: int, db_path: Path = config.DB_PATH) -> None:
    """Đánh dấu tác vụ lỗi đã chạy lại thành công."""
    now = datetime.now(UTC).isoformat()
    with get_connection(db_path) as conn:
        conn.execute(
            """
            UPDATE failed_tasks
            SET status = 'resolved', updated_at = ?
            WHERE id = ?
            """,
            (now, task_id),
        )


def increment_failed_task_retry(
    task_id: int,
    error_message: str,
    max_retries: int = config.MAX_RETRY_COUNT,
    db_path: Path = config.DB_PATH,
) -> None:
    """Tăng số lần thử lại; nếu vượt quá giới hạn thì chuyển sang trạng thái 'failed'."""
    now = datetime.now(UTC).isoformat()
    with get_connection(db_path) as conn:
        row = conn.execute(
            "SELECT retry_count FROM failed_tasks WHERE id = ?",
            (task_id,),
        ).fetchone()
        if not row:
            return

        new_count = int(row["retry_count"]) + 1
        new_status = "failed" if new_count >= max_retries else "pending"
        conn.execute(
            """
            UPDATE failed_tasks
            SET retry_count = ?, status = ?, error_message = ?, updated_at = ?
            WHERE id = ?
            """,
            (new_count, new_status, error_message, now, task_id),
        )

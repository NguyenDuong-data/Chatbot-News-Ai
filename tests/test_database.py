"""Unit tests cho module SQLite Database (lưu bài, chống trùng, truy vấn & retry lỗi)."""

from pathlib import Path
from typing import Any

from src.step2_etl_db import database, etl


def _sample_article(
    title: str,
    url: str,
    content: str,
    category: str = "release_note",
) -> dict[str, Any]:
    item = etl.transform_item(
        {
            "source_name": "GitHub:test/repo",
            "source_type": "api",
            "category": category,
            "title": title,
            "url": url,
            "raw_content": content,
            "published_at": "2026-12-16T00:00:00Z",
            "fetched_at": "2026-12-17T00:00:00Z",
        }
    )
    assert item is not None
    return item


def test_save_articles_insert_skip_and_update(tmp_path: Path) -> None:
    db_file = tmp_path / "test.db"
    database.init_db(db_file)

    art1 = _sample_article("pandas 3.1.0", "https://example.com/p31", "Initial notes")
    stats1 = database.save_articles([art1], db_path=db_file)
    assert stats1 == {"inserted": 1, "updated": 0, "skipped": 0}

    # Chạy lại đúng bài cũ -> bỏ qua trùng
    stats2 = database.save_articles([art1], db_path=db_file)
    assert stats2 == {"inserted": 0, "updated": 0, "skipped": 1}

    # Cùng URL nhưng nội dung thay đổi -> cập nhật
    art1_updated = _sample_article(
        "pandas 3.1.0", "https://example.com/p31", "Updated release notes"
    )
    stats3 = database.save_articles([art1_updated], db_path=db_file)
    assert stats3 == {"inserted": 0, "updated": 1, "skipped": 0}


def test_query_articles_by_keyword_and_category(tmp_path: Path) -> None:
    db_file = tmp_path / "test.db"
    database.init_db(db_file)

    articles = [
        _sample_article(
            "pandas 3.1.0", "https://example.com/1", "Faster read_csv", "release_note"
        ),
        _sample_article(
            "Robot Arm AI", "https://example.com/2", "Jetson simulation", "news"
        ),
    ]
    database.save_articles(articles, db_path=db_file)

    rows = database.query_articles(
        keyword="read_csv", category="release_note", db_path=db_file
    )
    assert len(rows) == 1
    assert rows[0]["title"] == "pandas 3.1.0"


def test_failed_tasks_lifecycle(tmp_path: Path) -> None:
    db_file = tmp_path / "test.db"
    database.init_db(db_file)

    database.record_failed_task(
        source_name="arXiv",
        source_type="arxiv",
        target_url="cat:cs.AI",
        error_message="Read timed out",
        db_path=db_file,
    )
    pending = database.get_pending_failed_tasks(max_retries=3, db_path=db_file)
    assert len(pending) == 1
    task_id = int(pending[0]["id"])

    database.increment_failed_task_retry(
        task_id, "Still timing out", max_retries=3, db_path=db_file
    )
    database.mark_failed_task_resolved(task_id, db_path=db_file)
    assert database.get_pending_failed_tasks(max_retries=3, db_path=db_file) == []
    all_failed = database.get_all_failed_tasks(db_path=db_file)
    assert len(all_failed) == 1
    assert all_failed[0]["status"] == "resolved"


def test_fts5_search_and_recent_runs(tmp_path: Path) -> None:
    db_file = tmp_path / "fts.db"
    database.init_db(db_file)

    articles = [
        _sample_article(
            "pandas 3.1.0 release",
            "https://example.com/p31",
            "Faster parallel read_csv and DataFrame.select",
            "release_note",
        ),
        _sample_article(
            "General AI news",
            "https://example.com/ai",
            "Discussion about hardware accelerators",
            "news",
        ),
    ]
    stats = database.save_articles(articles, db_path=db_file)
    database.log_run("success", 2, stats, db_path=db_file)

    fts_hits = database.fts_search("pandas 3.1.0", limit=5, db_path=db_file)
    assert len(fts_hits) == 1
    assert fts_hits[0]["title"] == "pandas 3.1.0 release"

    runs = database.get_recent_runs(limit=5, db_path=db_file)
    assert len(runs) == 1
    assert runs[0]["status"] == "success"
    assert runs[0]["items_inserted"] == 2

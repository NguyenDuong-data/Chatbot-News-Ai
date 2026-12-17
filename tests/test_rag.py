"""Unit tests cho module RAG (chia đoạn văn bản & tìm kiếm từ khóa SQLite)."""

from pathlib import Path

from src.step2_etl_db import database, etl
from src.step4_rag_ui import rag


def test_chunk_text_splits_long_content_with_overlap() -> None:
    paragraph = "Data and AI systems process knowledge automatically. " * 40
    chunks = rag.chunk_text(paragraph, chunk_size=300, overlap=50)
    assert len(chunks) > 3
    assert all(len(c) <= 300 for c in chunks)


def test_keyword_search_ranks_title_match_higher(tmp_path: Path) -> None:
    db_file = tmp_path / "rag_test.db"
    database.init_db(db_file)

    item_body_only = etl.transform_item(
        {
            "source_name": "Blog",
            "source_type": "rss",
            "category": "news",
            "title": "General ML Update",
            "url": "https://example.com/general",
            "raw_content": "This article briefly mentions tokenizers once.",
            "published_at": "2026-12-16T00:00:00Z",
            "fetched_at": "2026-12-17T00:00:00Z",
        }
    )
    item_title_match = etl.transform_item(
        {
            "source_name": "Blog",
            "source_type": "rss",
            "category": "news",
            "title": "tokenizers v1.0.0 Release",
            "url": "https://example.com/tokenizers",
            "raw_content": "Major speedups in tokenizers v1.0.0.",
            "published_at": "2026-12-16T00:00:00Z",
            "fetched_at": "2026-12-17T00:00:00Z",
        }
    )
    assert item_body_only is not None and item_title_match is not None
    database.save_articles([item_body_only, item_title_match], db_path=db_file)

    results = rag.keyword_search("tokenizers", top_k=2, db_path=db_file)
    assert len(results) == 2
    assert results[0]["title"] == "tokenizers v1.0.0 Release"

"""Unit tests cho module ETL (làm sạch HTML, chuẩn hóa URL/ngày và lọc trùng)."""

from src.step2_etl_db import etl


def test_clean_html_to_text_removes_noise_tags() -> None:
    raw_html = """
    <html>
      <body>
        <nav>Login | Home</nav>
        <script>console.log('ignore');</script>
        <article>
          <h1>PyTorch 2.7</h1>
          <p>Faster training and better compiler support.</p>
        </article>
        <footer>Copyright 2026</footer>
      </body>
    </html>
    """
    cleaned = etl.clean_html_to_text(raw_html)
    assert "PyTorch 2.7" in cleaned
    assert "Faster training" in cleaned
    assert "Login" not in cleaned
    assert "console.log" not in cleaned
    assert "Copyright" not in cleaned


def test_normalize_url_removes_utm_and_fragment() -> None:
    dirty = "HTTPS://Example.COM/blog/ai/?utm_source=rss&id=42#top"
    assert etl.normalize_url(dirty) == "https://example.com/blog/ai?id=42"


def test_normalize_date_handles_iso_and_rfc2822() -> None:
    assert etl.normalize_date("2026-12-15T00:01:25Z") == "2026-12-15T00:01:25+00:00"
    assert (
        etl.normalize_date("Wed, 16 Dec 2026 12:20:44 GMT")
        == "2026-12-16T12:20:44+00:00"
    )


def test_run_etl_deduplicates_within_batch() -> None:
    raw_items = [
        {
            "source_name": "Blog",
            "source_type": "rss",
            "category": "news",
            "title": "New AI Model",
            "url": "https://example.com/post-1/?utm_source=x",
            "raw_content": "<p>Hello AI</p>",
            "published_at": "2026-12-16T00:00:00Z",
            "fetched_at": "2026-12-17T00:00:00Z",
        },
        {
            # Trùng URL sau khi chuẩn hóa
            "source_name": "Blog",
            "source_type": "rss",
            "category": "news",
            "title": "New AI Model",
            "url": "https://example.com/post-1",
            "raw_content": "<p>Hello AI</p>",
            "published_at": "2026-12-16T00:00:00Z",
            "fetched_at": "2026-12-17T00:00:00Z",
        },
        {
            # Khác URL nhưng trùng hoàn toàn tiêu đề + nội dung
            "source_name": "Mirror",
            "source_type": "rss",
            "category": "news",
            "title": "New AI Model",
            "url": "https://mirror.com/post-1",
            "raw_content": "Hello AI",
            "published_at": "2026-12-16T00:00:00Z",
            "fetched_at": "2026-12-17T00:00:00Z",
        },
    ]
    cleaned = etl.run_etl(raw_items)
    assert len(cleaned) == 1
    assert cleaned[0]["content"] == "Hello AI"

"""Bước 2a (ETL): Làm sạch HTML, chuẩn hóa ngày/URL và lọc trùng dữ liệu."""

import hashlib
import re
from datetime import UTC, datetime
from email.utils import parsedate_to_datetime
from typing import Any
from urllib.parse import parse_qsl, urlencode, urlparse, urlunparse

import trafilatura
from bs4 import BeautifulSoup

NOISE_TAGS = ("script", "style", "nav", "footer", "header", "aside", "noscript", "svg")
HTML_HINT_PATTERN = re.compile(
    r"<(html|body|article|main|div|p|h1|h2|section|br)\b", re.IGNORECASE
)


def clean_html_to_text(raw_text: str) -> str:
    """Chuyển HTML hoặc văn bản thô thành chữ sạch, bỏ menu/script/khoảng trắng thừa."""
    if not raw_text:
        return ""

    text = raw_text
    if HTML_HINT_PATTERN.search(raw_text):
        # Loại bỏ trước các thẻ rác rõ ràng (menu, chân trang, script) rồi mới bóc tách thân bài
        soup = BeautifulSoup(raw_text, "html.parser")
        for tag in soup(NOISE_TAGS):
            tag.decompose()

        extracted = trafilatura.extract(
            str(soup),
            include_comments=False,
            include_tables=True,
        )
        if extracted:
            text = extracted
        else:
            main_node = soup.find("article") or soup.find("main") or soup.body or soup
            text = main_node.get_text(separator="\n")

    # Chuẩn hóa xuống dòng và khoảng trắng
    text = text.replace("\r\n", "\n").replace("\r", "\n")
    lines = [re.sub(r"[ \t]+", " ", line).strip() for line in text.split("\n")]
    cleaned = "\n".join(line for line in lines if line)
    return re.sub(r"\n{3,}", "\n\n", cleaned).strip()


def normalize_url(url: str) -> str:
    """Chuẩn hóa URL: bỏ các tham số tracking utm_* và dấu / thừa ở cuối."""
    if not url:
        return ""

    parsed = urlparse(url.strip())
    clean_query = [
        (k, v)
        for k, v in parse_qsl(parsed.query, keep_blank_values=True)
        if not k.lower().startswith("utm_")
    ]
    path = parsed.path.rstrip("/") or "/"
    return urlunparse(
        (
            parsed.scheme.lower(),
            parsed.netloc.lower(),
            path,
            parsed.params,
            urlencode(clean_query),
            "",  # Bỏ fragment (#section) để tránh trùng URL
        )
    )


def normalize_date(date_str: str) -> str:
    """Đưa các định dạng ngày (ISO-8601 từ GitHub, RFC 2822 từ RSS) về chuẩn UTC ISO-8601."""
    if not date_str:
        return ""

    raw = date_str.strip()
    try:
        dt = datetime.fromisoformat(raw)
    except ValueError:
        try:
            dt = parsedate_to_datetime(raw)
        except (TypeError, ValueError):
            return raw

    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=UTC)
    return dt.astimezone(UTC).isoformat()


def compute_content_hash(title: str, content: str) -> str:
    """Tạo mã băm SHA-256 để phát hiện bài viết trùng lặp hoặc đã thay đổi nội dung."""
    payload = f"{title.strip().lower()}\n{content.strip()}".encode()
    return hashlib.sha256(payload).hexdigest()


def transform_item(raw_item: dict[str, Any]) -> dict[str, Any] | None:
    """Chuẩn hóa một mục dữ liệu thô thành bản ghi sạch sẵn sàng lưu vào SQLite."""
    title = " ".join(str(raw_item.get("title") or "").split())
    url = normalize_url(str(raw_item.get("url") or ""))
    if not title or not url:
        return None

    content = clean_html_to_text(str(raw_item.get("raw_content") or ""))
    return {
        "source_name": str(raw_item.get("source_name") or "unknown").strip(),
        "source_type": str(raw_item.get("source_type") or "unknown").strip(),
        "category": str(raw_item.get("category") or "general").strip(),
        "title": title,
        "url": url,
        "content": content,
        "published_at": normalize_date(str(raw_item.get("published_at") or "")),
        "fetched_at": normalize_date(str(raw_item.get("fetched_at") or "")),
        "content_hash": compute_content_hash(title, content),
        "metadata": raw_item.get("metadata") or {},
    }


def run_etl(raw_items: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Chạy làm sạch, chuẩn hóa và loại bỏ bản ghi trùng lặp trong cùng một đợt."""
    cleaned_items: list[dict[str, Any]] = []
    seen_urls: set[str] = set()
    seen_hashes: set[str] = set()

    for raw in raw_items:
        item = transform_item(raw)
        if item is None:
            continue
        if item["url"] in seen_urls or item["content_hash"] in seen_hashes:
            continue

        seen_urls.add(item["url"])
        seen_hashes.add(item["content_hash"])
        cleaned_items.append(item)

    return cleaned_items

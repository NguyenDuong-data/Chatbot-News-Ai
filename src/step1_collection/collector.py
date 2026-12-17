"""Bước 1 (+ Logging & Tracking lỗi): Thu thập dữ liệu thô từ API, RSS và Web."""

import json
import sys
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import feedparser
import requests

# Đảm bảo chạy trực tiếp file vẫn tìm thấy config và src
PROJECT_ROOT = Path(__file__).resolve().parent.parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from src import config
from src.step3_automation.logger import get_logger

logger = get_logger("collector")


def _fetch_url(
    url: str,
    params: dict[str, Any] | None = None,
    headers: dict[str, str] | None = None,
) -> tuple[requests.Response | None, str]:
    """Gửi HTTP GET với timeout và User-Agent chuẩn; trả về (response, error_message)."""
    merged_headers = {"User-Agent": config.USER_AGENT}
    if headers:
        merged_headers.update(headers)

    try:
        response = requests.get(
            url,
            params=params,
            headers=merged_headers,
            timeout=config.REQUEST_TIMEOUT,
        )
        response.raise_for_status()
        return response, ""
    except requests.RequestException as exc:
        err = str(exc)
        logger.error("Lỗi kết nối %s -> %s", url, err)
        return None, err


def _utc_now_iso() -> str:
    """Trả về thời điểm hiện tại theo chuẩn UTC ISO-8601."""
    return datetime.now(UTC).isoformat()


def fetch_webpage_html(
    url: str,
    source_name: str = "web",
    errors: list[dict[str, str]] | None = None,
) -> str:
    """Web Crawling: tải toàn bộ mã HTML của một bài viết khi RSS không có sẵn nội dung."""
    if not url:
        return ""
    response, err = _fetch_url(url)
    if response is None:
        if errors is not None:
            errors.append(
                {
                    "source_name": source_name,
                    "source_type": "web",
                    "target_url": url,
                    "error_message": err,
                }
            )
        return ""
    return response.text


def fetch_github_releases(
    repo: str,
    limit: int = config.DEFAULT_LIMIT,
    errors: list[dict[str, str]] | None = None,
) -> list[dict[str, Any]]:
    """Lấy danh sách các phiên bản phát hành mới nhất từ GitHub Releases API."""
    url = f"https://api.github.com/repos/{repo}/releases"
    headers = {"Accept": "application/vnd.github+json"}
    response, err = _fetch_url(url, params={"per_page": limit}, headers=headers)
    if response is None:
        if errors is not None:
            errors.append(
                {
                    "source_name": f"GitHub:{repo}",
                    "source_type": "github_release",
                    "target_url": repo,
                    "error_message": err,
                }
            )
        return []

    items: list[dict[str, Any]] = []
    fetched_at = _utc_now_iso()
    for release in response.json():
        tag = release.get("tag_name") or ""
        name = release.get("name") or tag
        items.append(
            {
                "source_name": f"GitHub:{repo}",
                "source_type": "api",
                "category": "release_note",
                "title": f"{repo} {name}".strip(),
                "url": release.get("html_url", ""),
                "raw_content": release.get("body") or "",
                "published_at": release.get("published_at") or "",
                "fetched_at": fetched_at,
                "metadata": {
                    "repo": repo,
                    "tag_name": tag,
                    "prerelease": bool(release.get("prerelease", False)),
                },
            }
        )
    return items


def fetch_rss_feed(
    source_name: str,
    feed_url: str,
    limit: int = config.DEFAULT_LIMIT,
    errors: list[dict[str, str]] | None = None,
) -> list[dict[str, Any]]:
    """Lấy bài viết mới nhất từ một kênh RSS/Atom feed; tự cào web nếu RSS trống nội dung."""
    response, err = _fetch_url(feed_url)
    if response is None:
        if errors is not None:
            errors.append(
                {
                    "source_name": source_name,
                    "source_type": "rss",
                    "target_url": feed_url,
                    "error_message": err,
                }
            )
        return []

    parsed = feedparser.parse(response.text)
    items: list[dict[str, Any]] = []
    fetched_at = _utc_now_iso()

    for entry in parsed.entries[:limit]:
        link = entry.get("link", "")
        content = ""
        source_type = "rss"

        if entry.get("content"):
            content = entry["content"][0].get("value", "")
        elif entry.get("summary"):
            content = entry.get("summary", "")

        # Nếu RSS không nhúng sẵn nội dung bài viết -> cào HTML trực tiếp từ link
        if not content.strip() and link:
            logger.info("Cào nội dung web: %s", link)
            content = fetch_webpage_html(link, source_name=source_name, errors=errors)
            source_type = "rss+web"

        items.append(
            {
                "source_name": source_name,
                "source_type": source_type,
                "category": "news",
                "title": entry.get("title", "").strip(),
                "url": link,
                "raw_content": content,
                "published_at": entry.get("published", ""),
                "fetched_at": fetched_at,
                "metadata": {
                    "author": entry.get("author", ""),
                    "feed_url": feed_url,
                },
            }
        )
    return items


def fetch_arxiv_papers(
    query: str = config.ARXIV_QUERY,
    limit: int = config.DEFAULT_LIMIT,
    errors: list[dict[str, str]] | None = None,
) -> list[dict[str, Any]]:
    """Lấy các bài báo nghiên cứu AI/ML mới nhất từ arXiv API (Atom XML)."""
    params = {
        "search_query": query,
        "sortBy": "submittedDate",
        "sortOrder": "descending",
        "max_results": limit,
    }
    response, err = _fetch_url(config.ARXIV_API_URL, params=params)
    if response is None:
        if errors is not None:
            errors.append(
                {
                    "source_name": "arXiv",
                    "source_type": "arxiv",
                    "target_url": query,
                    "error_message": err,
                }
            )
        return []

    parsed = feedparser.parse(response.text)
    items: list[dict[str, Any]] = []
    fetched_at = _utc_now_iso()

    for entry in parsed.entries:
        authors = [a.get("name", "") for a in entry.get("authors", []) if a.get("name")]
        items.append(
            {
                "source_name": "arXiv",
                "source_type": "api",
                "category": "paper",
                "title": " ".join(entry.get("title", "").split()),
                "url": entry.get("link", ""),
                "raw_content": entry.get("summary", "").strip(),
                "published_at": entry.get("published", ""),
                "fetched_at": fetched_at,
                "metadata": {
                    "authors": authors,
                },
            }
        )
    return items


def collect_with_errors(
    limit_per_source: int = config.DEFAULT_LIMIT,
) -> tuple[list[dict[str, Any]], list[dict[str, str]]]:
    """Chạy thu thập từ toàn bộ các nguồn và trả về (danh_sách_bài, danh_sách_lỗi)."""
    all_items: list[dict[str, Any]] = []
    errors: list[dict[str, str]] = []

    for repo in config.GITHUB_REPOS:
        logger.info("Đang lấy GitHub releases: %s", repo)
        all_items.extend(
            fetch_github_releases(repo, limit=limit_per_source, errors=errors)
        )

    for feed in config.RSS_FEEDS:
        logger.info("Đang lấy RSS: %s", feed["name"])
        all_items.extend(
            fetch_rss_feed(
                feed["name"], feed["url"], limit=limit_per_source, errors=errors
            )
        )

    if config.ENABLE_ARXIV:
        logger.info("Đang lấy arXiv papers")
        all_items.extend(fetch_arxiv_papers(limit=limit_per_source, errors=errors))

    return all_items, errors


def collect_all(limit_per_source: int = config.DEFAULT_LIMIT) -> list[dict[str, Any]]:
    """Hàm rút gọn chỉ trả về danh sách bài thu thập được."""
    items, _ = collect_with_errors(limit_per_source=limit_per_source)
    return items


def retry_single_task(
    task: dict[str, Any],
    limit: int = config.DEFAULT_LIMIT,
) -> tuple[list[dict[str, Any]], str]:
    """Chạy lại một tác vụ thất bại đã lưu trong bảng failed_tasks."""
    task_type = task["source_type"]
    target = task["target_url"]
    source_name = task["source_name"]
    retry_errors: list[dict[str, str]] = []

    if task_type == "github_release":
        items = fetch_github_releases(target, limit=limit, errors=retry_errors)
    elif task_type == "rss":
        items = fetch_rss_feed(source_name, target, limit=limit, errors=retry_errors)
    elif task_type == "arxiv":
        items = fetch_arxiv_papers(query=target, limit=limit, errors=retry_errors)
    elif task_type == "web":
        html = fetch_webpage_html(target, source_name=source_name, errors=retry_errors)
        items = (
            [
                {
                    "source_name": source_name,
                    "source_type": "web",
                    "category": "news",
                    "title": target,
                    "url": target,
                    "raw_content": html,
                    "published_at": "",
                    "fetched_at": _utc_now_iso(),
                    "metadata": {},
                }
            ]
            if html
            else []
        )
    else:
        return [], f"Không hỗ trợ loại tác vụ: {task_type}"

    if retry_errors:
        return [], retry_errors[0]["error_message"]
    return items, ""


def save_raw_snapshot(items: list[dict[str, Any]]) -> Path:
    """Lưu dữ liệu thô ra file JSON để kiểm tra và dùng cho bước ETL."""
    config.RAW_DATA_DIR.mkdir(parents=True, exist_ok=True)
    output_path = config.RAW_DATA_DIR / "latest_raw.json"
    output_path.write_text(
        json.dumps(items, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    return output_path


if __name__ == "__main__":
    results, errs = collect_with_errors()
    saved_path = save_raw_snapshot(results)
    logger.info(
        "Hoàn tất! Thu thập %d mục, lỗi %d nguồn. Lưu tại: %s",
        len(results),
        len(errs),
        saved_path,
    )

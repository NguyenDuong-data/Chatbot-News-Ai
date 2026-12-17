"""Bước 4a (NLP & RAG): Chia đoạn văn bản, tìm kiếm từ khóa + ngữ nghĩa (ChromaDB) và hỏi đáp."""

import re
import sys
from pathlib import Path
from typing import Any

import chromadb
import requests
from chromadb.api.types import Metadata, Where

# Đảm bảo chạy trực tiếp file vẫn tìm thấy config và src
PROJECT_ROOT = Path(__file__).resolve().parent.parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from src import config
from src.step2_etl_db import database
from src.step3_automation.logger import get_logger

logger = get_logger("rag")
COLLECTION_NAME = "knowledge_chunks"


def chunk_text(
    text: str,
    chunk_size: int = config.CHUNK_SIZE,
    overlap: int = config.CHUNK_OVERLAP,
) -> list[str]:
    """Chia văn bản dài thành các đoạn nhỏ có gối đầu nhẹ để giữ ngữ cảnh."""
    cleaned = text.strip()
    if not cleaned:
        return []
    if len(cleaned) <= chunk_size:
        return [cleaned]

    chunks: list[str] = []
    start = 0
    step = max(chunk_size - overlap, 100)

    while start < len(cleaned):
        end = min(start + chunk_size, len(cleaned))
        # Cố gắng ngắt ở dấu xuống dòng hoặc khoảng trắng gần cuối đoạn cho đẹp
        if end < len(cleaned):
            break_pos = cleaned.rfind("\n", start + step // 2, end)
            if break_pos == -1:
                break_pos = cleaned.rfind(" ", start + step // 2, end)
            if break_pos != -1:
                end = break_pos

        piece = cleaned[start:end].strip()
        if piece:
            chunks.append(piece)

        if end >= len(cleaned):
            break
        start = max(end - overlap, start + 1)

    return chunks


def _get_collection(chroma_dir: Path = config.CHROMA_DIR) -> chromadb.Collection:
    """Mở hoặc tạo mới bộ sưu tập vector trong ChromaDB cục bộ."""
    chroma_dir.mkdir(parents=True, exist_ok=True)
    client = chromadb.PersistentClient(path=str(chroma_dir))
    return client.get_or_create_collection(
        name=COLLECTION_NAME,
        metadata={"hnsw:space": "cosine"},
    )


def build_index(
    db_path: Path = config.DB_PATH,
    chroma_dir: Path = config.CHROMA_DIR,
    force_rebuild: bool = False,
) -> dict[str, int]:
    """Lập chỉ mục tăng dần: chỉ embed các bài mới hoặc bài có content_hash thay đổi."""
    database.init_db(db_path)
    collection = _get_collection(chroma_dir)
    is_empty_index = collection.count() == 0

    where_sql = (
        ""
        if (force_rebuild or is_empty_index)
        else "WHERE indexed_hash != content_hash"
    )
    with database.get_connection(db_path) as conn:
        rows = conn.execute(
            f"""
            SELECT id, source_name, category, title, url, content, published_at, content_hash
            FROM articles
            {where_sql}
            ORDER BY id ASC
            """
        ).fetchall()

    if not rows:
        logger.info("Chỉ mục RAG đã đồng bộ sẵn (0 bài cần cập nhật).")
        return {"articles": 0, "chunks": 0}

    ids: list[str] = []
    documents: list[str] = []
    metadatas: list[Metadata] = []
    updated_pairs: list[tuple[str, int]] = []

    for row in rows:
        article_id = int(row["id"])
        # Xóa chunk cũ của bài đã sửa để tránh tồn tại đoạn văn lỗi thời
        if not is_empty_index:
            collection.delete(where={"article_id": article_id})

        base_text = f"{row['title']}\n\n{row['content']}".strip()
        chunks = chunk_text(base_text)
        for idx, piece in enumerate(chunks):
            ids.append(f"article_{article_id}_chunk_{idx}")
            documents.append(piece)
            metadatas.append(
                {
                    "article_id": article_id,
                    "chunk_index": idx,
                    "title": str(row["title"]),
                    "source_name": str(row["source_name"]),
                    "category": str(row["category"]),
                    "url": str(row["url"]),
                    "published_at": str(row["published_at"] or ""),
                }
            )
        updated_pairs.append((str(row["content_hash"]), article_id))

    if ids:
        # Upsert theo lô nhỏ để tiết kiệm RAM
        batch_size = 64
        for i in range(0, len(ids), batch_size):
            collection.upsert(
                ids=ids[i : i + batch_size],
                documents=documents[i : i + batch_size],
                metadatas=metadatas[i : i + batch_size],
            )

    with database.get_connection(db_path) as conn:
        conn.executemany(
            "UPDATE articles SET indexed_hash = ? WHERE id = ?",
            updated_pairs,
        )

    stats = {"articles": len(rows), "chunks": len(ids)}
    logger.info(
        "Đã lập chỉ mục tăng dần RAG: %d bài viết -> %d đoạn vector.",
        stats["articles"],
        stats["chunks"],
    )
    return stats


def keyword_search(
    query: str,
    top_k: int = config.TOP_K_RESULTS,
    category: str | None = None,
    db_path: Path = config.DB_PATH,
) -> list[dict[str, Any]]:
    """Tìm kiếm từ khóa tốc độ cao bằng SQLite FTS5 + xếp hạng BM25."""
    rows = database.fts_search(query, limit=top_k, category=category, db_path=db_path)
    tokens = [t.lower() for t in re.findall(r"[a-zA-Z0-9_.\-]+", query) if len(t) >= 2]

    results: list[dict[str, Any]] = []
    for row in rows:
        content = str(row["content"])
        content_lower = content.lower()
        snippet = content[:1200].strip()
        for tok in tokens:
            pos = content_lower.find(tok)
            if pos != -1:
                start = max(0, pos - 200)
                snippet = content[start : start + 1200].strip()
                break

        results.append(
            {
                "title": row["title"],
                "source_name": row["source_name"],
                "category": row["category"],
                "url": row["url"],
                "published_at": row["published_at"],
                "snippet": snippet,
                "full_content": content,
                "score": round(-float(row["bm25_rank"]), 4),
                "match_type": "keyword",
            }
        )
    return results


def semantic_search(
    query: str,
    top_k: int = config.TOP_K_RESULTS,
    category: str | None = None,
    chroma_dir: Path = config.CHROMA_DIR,
) -> list[dict[str, Any]]:
    """Tìm kiếm theo ngữ nghĩa bằng ChromaDB vector index."""
    try:
        collection = _get_collection(chroma_dir)
        total = collection.count()
        if total == 0:
            return []

        where_filter: Where | None = {"category": category} if category else None
        result = collection.query(
            query_texts=[query],
            n_results=min(top_k * 2, total),
            where=where_filter,
        )
    except Exception as exc:  # noqa: BLE001 — fallback về keyword search nếu ChromaDB lỗi
        logger.warning(
            "Không thể truy vấn ChromaDB (%s), tạm dùng tìm kiếm từ khóa.", exc
        )
        return []

    docs = (result.get("documents") or [[]])[0]
    metas = (result.get("metadatas") or [[]])[0]
    dists = (result.get("distances") or [[]])[0]

    matches: list[dict[str, Any]] = []
    for doc, meta, dist in zip(docs, metas, dists):
        similarity = max(0.0, 1.0 - float(dist))
        matches.append(
            {
                "title": meta.get("title", ""),
                "source_name": meta.get("source_name", ""),
                "category": meta.get("category", ""),
                "url": meta.get("url", ""),
                "published_at": meta.get("published_at", ""),
                "snippet": doc[:600].strip(),
                "score": round(similarity, 4),
                "match_type": "semantic",
            }
        )
    return matches[:top_k]


def hybrid_search(
    query: str,
    top_k: int = config.TOP_K_RESULTS,
    category: str | None = None,
) -> list[dict[str, Any]]:
    """Kết hợp tìm kiếm từ khóa (SQLite) + tìm kiếm ngữ nghĩa (ChromaDB) bằng RRF."""
    kw_results = keyword_search(query, top_k=top_k, category=category)
    sem_results = semantic_search(query, top_k=top_k, category=category)

    combined: dict[str, dict[str, Any]] = {}
    rrf_k = 60

    for rank, item in enumerate(kw_results, start=1):
        url = item["url"]
        combined[url] = {
            **item,
            "rrf_score": 1.0 / (rrf_k + rank),
            "match_type": "từ khóa",
        }

    for rank, item in enumerate(sem_results, start=1):
        url = item["url"]
        rrf_add = 1.0 / (rrf_k + rank)
        if url in combined:
            combined[url]["rrf_score"] += rrf_add
            combined[url]["match_type"] = "từ khóa + ngữ nghĩa"
        else:
            combined[url] = {**item, "rrf_score": rrf_add, "match_type": "ngữ nghĩa"}

    ranked = sorted(combined.values(), key=lambda x: x["rrf_score"], reverse=True)[
        :top_k
    ]

    # Bổ sung toàn văn nội dung từ SQLite cho các kết quả chỉ đến từ semantic_search
    missing_urls = [item["url"] for item in ranked if not item.get("full_content")]
    if missing_urls:
        placeholders = ",".join("?" for _ in missing_urls)
        with database.get_connection() as conn:
            rows = conn.execute(
                f"SELECT url, content FROM articles WHERE url IN ({placeholders})",
                missing_urls,
            ).fetchall()
        content_map = {row["url"]: row["content"] for row in rows}
        for item in ranked:
            if not item.get("full_content"):
                item["full_content"] = content_map.get(item["url"], item["snippet"])

    return ranked


def _get_latest_articles_as_sources(
    limit: int = 5,
    category: str | None = None,
) -> list[dict[str, Any]]:
    """Lấy các bài mới nhất từ SQLite khi người dùng hỏi tổng hợp tin gần đây."""
    rows = database.query_articles(limit=limit, category=category)
    return [
        {
            "title": row["title"],
            "source_name": row["source_name"],
            "category": row["category"],
            "url": row["url"],
            "published_at": row["published_at"],
            "snippet": str(row["content"])[:900].strip(),
            "full_content": str(row["content"]),
            "score": 1.0,
            "match_type": "mới nhất",
        }
        for row in rows
    ]


def _call_llm_if_configured(
    question: str,
    sources: list[dict[str, Any]],
    chat_history: list[dict[str, Any]] | None = None,
) -> str | None:
    """Gọi Gemini hoặc OpenAI để trò chuyện tự nhiên hoàn toàn bằng tiếng Việt kèm nguồn."""
    context_parts = [
        f"[{idx}] Tiêu đề: {s['title']}\n"
        f"Nguồn: {s['source_name']} | Ngày: {s['published_at'][:10] or 'N/A'}\n"
        f"Link: {s['url']}\n"
        f"Nội dung trích xuất: {s['snippet'][:1000]}"
        for idx, s in enumerate(sources, start=1)
    ]

    history_lines: list[str] = []
    if chat_history:
        for msg in chat_history[-6:]:
            role_vn = "Người dùng" if msg.get("role") == "user" else "Trợ lý"
            text = str(msg.get("content") or "")[:500]
            history_lines.append(f"{role_vn}: {text}")

    history_block = (
        f"Lịch sử trò chuyện gần đây:\n{chr(10).join(history_lines)}\n\n"
        if history_lines
        else ""
    )
    context_block = (
        f"Tài liệu từ kho dữ liệu Data & AI:\n{chr(10).join(context_parts)}\n\n"
        if context_parts
        else "Hiện không có tài liệu khớp trực tiếp trong kho dữ liệu.\n\n"
    )

    prompt = (
        "Bạn là trợ lý AI thân thiện, thông minh của nền tảng Data & AI Knowledge Hub.\n"
        "Quy tắc trả lời BẮT BUỘC:\n"
        "1. LUÔN trả lời ĐẦY ĐỦ, chi tiết, dễ hiểu và HOÀN TOÀN BẰNG TIẾNG VIỆT. Nếu tài liệu gốc "
        "bằng tiếng Anh, hãy dịch và diễn giải trọn vẹn nội dung sang tiếng Việt mượt mà "
        "(chỉ giữ tên riêng/tên hàm như PyTorch, Pandas, OpenAI, LLM).\n"
        "2. Trả lời thẳng toàn bộ thông tin ngay trong câu trả lời để người dùng đọc xong là hiểu hết, "
        "KHÔNG BAO GIỜ bảo người dùng 'bấm vào link để xem chi tiết' hay chỉ liệt kê link.\n"
        "3. Trò chuyện tự nhiên như một chatbot bình thường: nếu người dùng chào hỏi hoặc hỏi kiến thức chung, "
        "hãy trả lời tự nhiên, nhiệt tình.\n"
        "4. Nếu câu trả lời có dùng thông tin từ 'Tài liệu từ kho dữ liệu', ở dòng cuối cùng chỉ ghi gọn "
        "tên các nguồn đã tham khảo (ví dụ: *Nguồn: OpenAI News, VnExpress Số hóa, GitHub PyTorch*).\n"
        "5. Không bịa ra thông tin không có trong tài liệu.\n\n"
        f"{history_block}"
        f"{context_block}"
        f"Câu hỏi hiện tại của người dùng: {question}"
    )

    if config.GEMINI_API_KEY:
        url = (
            "https://generativelanguage.googleapis.com/v1beta/models/"
            f"{config.GEMINI_MODEL}:generateContent"
        )
        resp = requests.post(
            url,
            headers={"x-goog-api-key": config.GEMINI_API_KEY},
            json={
                "contents": [{"parts": [{"text": prompt}]}],
                "generationConfig": {
                    "maxOutputTokens": 2048,
                    "temperature": 0.4,
                },
            },
            timeout=30,
        )
        resp.raise_for_status()
        data = resp.json()
        parts = data["candidates"][0]["content"].get("parts", [])
        text_parts = [
            str(p["text"]) for p in parts if p.get("text") and not p.get("thought")
        ]
        return "".join(text_parts).strip()

    if config.OPENAI_API_KEY:
        resp = requests.post(
            "https://api.openai.com/v1/chat/completions",
            headers={"Authorization": f"Bearer {config.OPENAI_API_KEY}"},
            json={
                "model": "gpt-4o-mini",
                "messages": [{"role": "user", "content": prompt}],
            },
            timeout=30,
        )
        resp.raise_for_status()
        return resp.json()["choices"][0]["message"]["content"]

    return None


def answer_question(
    question: str,
    top_k: int = config.TOP_K_RESULTS,
    category: str | None = None,
    chat_history: list[dict[str, Any]] | None = None,
) -> dict[str, Any]:
    """Hỏi đáp RAG: tìm tài liệu liên quan -> trò chuyện tự nhiên bằng tiếng Việt kèm nguồn."""
    q_lower = question.lower()
    asks_latest = any(
        kw in q_lower
        for kw in (
            "mới nhất",
            "hôm nay",
            "gần đây",
            "tin mới",
            "nổi bật",
            "cập nhật gì",
        )
    )

    sources = hybrid_search(question, top_k=top_k, category=category)
    if asks_latest or not sources:
        latest = _get_latest_articles_as_sources(limit=top_k, category=category)
        seen_urls = {s["url"] for s in sources}
        for item in latest:
            if item["url"] not in seen_urls and len(sources) < top_k + 2:
                sources.append(item)
                seen_urls.add(item["url"])

    # Ưu tiên gọi LLM để trò chuyện tự nhiên bằng tiếng Việt
    if config.GEMINI_API_KEY or config.OPENAI_API_KEY:
        try:
            llm_answer = _call_llm_if_configured(
                question, sources, chat_history=chat_history
            )
            if llm_answer:
                return {"mode": "llm", "answer": llm_answer, "sources": sources}
        except (requests.RequestException, KeyError, ValueError) as exc:
            logger.warning(
                "Gọi LLM API thất bại (%s), chuyển về chế độ trích dẫn cục bộ.", exc
            )

    if not sources:
        return {
            "mode": "local",
            "answer": "Mình chưa tìm thấy tài liệu nào khớp trong kho dữ liệu hiện tại.",
            "sources": [],
        }

    # Chế độ dự phòng khi không có API key: hiển thị trực tiếp nội dung tìm được
    lines = [f"Tìm thấy **{len(sources)} kết quả phù hợp nhất** trong kho dữ liệu:\n"]
    for idx, src in enumerate(sources, start=1):
        date_short = src["published_at"][:10] if src["published_at"] else "N/A"
        excerpt = src["snippet"].strip()[:1000]
        if len(src["snippet"].strip()) > 1000:
            excerpt += "..."
        lines.append(
            f"### {idx}. {src['title']}\n"
            f"*Nguồn:* {src['source_name']} · *Ngày:* {date_short} · *Khớp theo:* {src['match_type']}\n\n"
            f"{excerpt}\n\n"
            f"---\n"
        )

    return {"mode": "local", "answer": "\n".join(lines), "sources": sources}


if __name__ == "__main__":
    build_index()
    sample_q = "What is new in pandas 3.1.0 or tokenizers v1.0.0?"
    print(f"\n=== TEST HỎI ĐÁP RAG: {sample_q} ===\n")
    res = answer_question(sample_q)
    print(res["answer"])

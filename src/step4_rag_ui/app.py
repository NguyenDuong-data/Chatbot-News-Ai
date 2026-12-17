"""Giao diện Web Chatbot RAG tối giản, hiện đại cho Data & AI Knowledge Hub."""

import sys
from pathlib import Path

import streamlit as st
import streamlit.components.v1 as components

PROJECT_ROOT = Path(__file__).resolve().parent.parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from src import config
from src.step2_etl_db import database
from src.step3_automation import pipeline
from src.step4_rag_ui import rag

st.set_page_config(
    page_title="Data & AI Knowledge Hub",
    page_icon="✦",
    layout="centered",
    initial_sidebar_state="expanded",
)

database.init_db()

CUSTOM_CSS = """
<style>
@import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700&display=swap');

html, body, [class*="css"] {
    font-family: 'Inter', -apple-system, BlinkMacSystemFont, 'Segoe UI', sans-serif;
}

/* Nền trắng tinh gọn & chỉ ẩn nút Deploy/Footer (giữ nguyên nút mở lại Sidebar) */
.stApp {
    background-color: #FFFFFF;
    color: #111827;
}

#MainMenu, footer, .stDeployButton, [data-testid="stAppDeployButton"] {
    display: none !important;
}

header[data-testid="stHeader"] {
    background: transparent !important;
}

[data-testid="stExpandSidebarButton"],
[data-testid="collapsedControl"] {
    visibility: visible !important;
    display: flex !important;
    color: #111827 !important;
}

/* Căn giữa khung chat gọn gàng như ChatGPT / Perplexity */
.main .block-container {
    max-width: 780px;
    padding-top: 2.2rem;
    padding-bottom: 6rem;
}

/* Thanh bên xám nhạt sạch sẽ */
section[data-testid="stSidebar"] {
    background-color: #F9FAFB;
    border-right: 1px solid #E5E7EB;
}

section[data-testid="stSidebar"] .block-container {
    padding-top: 1.5rem;
}

/* Huy hiệu & tiêu đề màn hình chào */
.hero-wrap {
    text-align: center;
    padding: 3.4rem 1rem 2rem 1rem;
}

.hero-badge {
    display: inline-block;
    font-size: 0.75rem;
    font-weight: 600;
    letter-spacing: 0.06em;
    color: #374151;
    background: #F3F4F6;
    border: 1px solid #E5E7EB;
    padding: 0.28rem 0.75rem;
    border-radius: 999px;
    margin-bottom: 1rem;
}

.hero-title {
    font-size: 2rem;
    font-weight: 700;
    color: #111827;
    letter-spacing: -0.025em;
    margin: 0 0 0.55rem 0;
}

.hero-sub {
    font-size: 0.96rem;
    color: #6B7280;
    margin: 0 auto;
    max-width: 500px;
    line-height: 1.55;
}

/* Nhãn trạng thái trong Sidebar */
.sidebar-brand {
    font-size: 1.05rem;
    font-weight: 700;
    color: #111827;
    letter-spacing: -0.015em;
    margin-bottom: 0.25rem;
}

.sidebar-meta {
    font-size: 0.82rem;
    color: #6B7280;
    margin-bottom: 0.9rem;
}

.status-pill {
    display: inline-flex;
    align-items: center;
    gap: 0.4rem;
    font-size: 0.78rem;
    font-weight: 500;
    padding: 0.28rem 0.65rem;
    border-radius: 999px;
    background: #FFFFFF;
    border: 1px solid #E5E7EB;
    color: #111827;
    margin-bottom: 1rem;
}

.status-dot {
    width: 7px;
    height: 7px;
    border-radius: 50%;
    background: #10B981;
    display: inline-block;
}

/* Khóa không cho gõ chữ vào dropdown selectbox, chỉ cho bấm chọn */
[data-testid="stSelectbox"] input {
    pointer-events: none !important;
    caret-color: transparent !important;
}

[data-testid="stSelectbox"] [data-baseweb="select"] {
    cursor: pointer !important;
}

/* Nút bấm gợi ý & nút thao tác */
div.stButton > button {
    border-radius: 12px;
    border: 1px solid #E5E7EB;
    background-color: #FFFFFF;
    color: #111827;
    font-weight: 500;
    font-size: 0.9rem;
    padding: 0.68rem 0.95rem;
    text-align: left;
    transition: background-color 0.15s ease, border-color 0.15s ease;
    box-shadow: 0 1px 2px rgba(17, 24, 39, 0.03);
}

div.stButton > button:hover {
    border-color: #D1D5DB;
    background-color: #F3F4F6;
    color: #111827;
}

/* Tin nhắn chat */
[data-testid="stChatMessage"] {
    background-color: transparent;
    padding: 0.85rem 0.5rem;
    border-radius: 14px;
}

[data-testid="stChatMessage"]:has([data-testid="stChatMessageAvatarUser"]) {
    background-color: #F3F4F6;
    padding: 0.85rem 1.15rem;
    margin-bottom: 0.5rem;
}

[data-testid="stChatMessageContent"] p {
    font-size: 0.96rem;
    line-height: 1.65;
    color: #111827;
}

/* Ô nhập câu hỏi bo tròn tinh tế */
[data-testid="stChatInput"] {
    background-color: #FFFFFF;
    border: 1px solid #D1D5DB;
    border-radius: 16px;
    box-shadow: 0 2px 12px rgba(17, 24, 39, 0.05);
}

[data-testid="stChatInput"]:focus-within {
    border-color: #111827;
    box-shadow: 0 4px 16px rgba(17, 24, 39, 0.08);
}

/* Khối nguồn tham khảo gọn gàng */
[data-testid="stExpander"] {
    background-color: #F9FAFB;
    border: 1px solid #E5E7EB;
    border-radius: 12px;
    margin-top: 0.45rem;
}
</style>
"""

st.markdown(CUSTOM_CSS, unsafe_allow_html=True)

CATEGORY_OPTIONS = {
    "Tất cả chủ đề": None,
    "Tin tức & Blog AI": "news",
    "Phiên bản thư viện": "release_note",
    "Bài báo nghiên cứu": "paper",
}

SUGGESTIONS = [
    "Pandas 3.1.0 có tính năng gì mới?",
    "OpenAI gần đây có thông báo gì nổi bật?",
    "LangChain phiên bản mới có thay đổi gì?",
    "Hugging Face Blog có gì mới về tokenizers?",
]


def _sync_streamlit_secrets() -> None:
    """Đọc API key từ Streamlit Cloud Secrets khi deploy online (nếu chưa có trong .env)."""
    for key in ("GEMINI_API_KEY", "OPENAI_API_KEY", "GEMINI_MODEL"):
        try:
            val = st.secrets.get(key)
        except Exception:  # noqa: BLE001 — local không có secrets.toml
            val = None
        if val and not getattr(config, key, ""):
            setattr(config, key, str(val).strip())


def _get_stats() -> tuple[int, int]:
    with database.get_connection() as conn:
        articles_cnt = int(conn.execute("SELECT COUNT(*) FROM articles").fetchone()[0])
        sources_cnt = int(conn.execute("SELECT COUNT(*) FROM sources").fetchone()[0])
    return articles_cnt, sources_cnt


def _handle_query(query: str, category: str | None) -> None:
    history_before = list(st.session_state.messages)
    st.session_state.messages.append({"role": "user", "content": query, "sources": []})
    with st.spinner("Đang suy nghĩ..."):
        result = rag.answer_question(
            query,
            category=category,
            chat_history=history_before,
        )
    st.session_state.messages.append(
        {
            "role": "assistant",
            "content": result["answer"],
            "sources": result.get("sources") or [],
        }
    )


_sync_streamlit_secrets()

if "messages" not in st.session_state:
    st.session_state.messages = []

total_articles, total_sources = _get_stats()
if total_articles == 0 and not st.session_state.get("bootstrapped"):
    with st.spinner("Đang thu thập dữ liệu Data & AI lần đầu (~20 giây)..."):
        pipeline.run_pipeline()
    st.session_state.bootstrapped = True
    st.rerun()

llm_ready = bool(config.GEMINI_API_KEY or config.OPENAI_API_KEY)

# --- Sidebar tối giản ---
with st.sidebar:
    st.markdown(
        '<div class="sidebar-brand">✦ Knowledge Hub</div>', unsafe_allow_html=True
    )
    st.markdown(
        f'<div class="sidebar-meta">{total_articles} bài viết · {total_sources} nguồn dữ liệu</div>',
        unsafe_allow_html=True,
    )
    mode_label = "Gemini AI (RAG)" if llm_ready else "Tìm kiếm cục bộ"
    st.markdown(
        f'<div class="status-pill"><span class="status-dot"></span>{mode_label}</div>',
        unsafe_allow_html=True,
    )

    if st.button("+ Cuộc trò chuyện mới", width="stretch"):
        st.session_state.messages = []
        st.rerun()

    st.divider()
    selected_label = st.selectbox(
        "Phạm vi tra cứu",
        options=list(CATEGORY_OPTIONS.keys()),
    )
    selected_category = CATEGORY_OPTIONS[selected_label]

    st.divider()
    if st.button("↻ Cập nhật dữ liệu mới", width="stretch"):
        with st.spinner("Đang cập nhật dữ liệu..."):
            stats = pipeline.run_pipeline()
        st.toast(
            f"Cập nhật xong: +{stats['inserted']} mới, {stats['updated']} sửa, {stats['skipped']} trùng."
        )
        st.rerun()

# --- Màn hình chính: Chỉ có Chatbot ---
if not st.session_state.messages:
    st.markdown(
        """
        <div class="hero-wrap">
            <div class="hero-badge">DATA &amp; AI KNOWLEDGE HUB</div>
            <h1 class="hero-title">Bạn muốn tìm hiểu gì hôm nay?</h1>
            <p class="hero-sub">
                Hỏi đáp trực tiếp trên các bản phát hành thư viện và tin tức AI mới nhất đã được thu thập tự động.
            </p>
        </div>
        """,
        unsafe_allow_html=True,
    )

    col_left, col_right = st.columns(2)
    for idx, prompt_text in enumerate(SUGGESTIONS):
        col = col_left if idx % 2 == 0 else col_right
        if col.button(prompt_text, key=f"suggest_{idx}", width="stretch"):
            _handle_query(prompt_text, selected_category)
            st.rerun()
else:
    for msg in st.session_state.messages:
        with st.chat_message(msg["role"]):
            st.markdown(msg["content"])

if user_query := st.chat_input("Nhập câu hỏi về Data & AI..."):
    _handle_query(user_query, selected_category)
    st.rerun()

# Nút cuộn nhanh về cuối trang (gọn nhẹ ở góc dưới bên phải)
SCROLL_BUTTON_JS = """
<script>
(function() {
    const doc = window.parent.document;
    const btnId = "hub-scroll-bottom-btn";
    let btn = doc.getElementById(btnId);

    const getScroller = () =>
        doc.querySelector('section[data-testid="stMain"]') ||
        doc.querySelector('section.main') ||
        doc.documentElement;

    if (!btn) {
        btn = doc.createElement("button");
        btn.id = btnId;
        btn.title = "Cuộn về cuối trang";
        btn.innerHTML = "&#8595;";
        Object.assign(btn.style, {
            position: "fixed",
            right: "28px",
            bottom: "96px",
            width: "40px",
            height: "40px",
            borderRadius: "999px",
            border: "1px solid #D1D5DB",
            background: "#FFFFFF",
            color: "#111827",
            fontSize: "18px",
            fontWeight: "600",
            cursor: "pointer",
            boxShadow: "0 4px 12px rgba(17, 24, 39, 0.12)",
            zIndex: "9999",
            display: "flex",
            alignItems: "center",
            justifyContent: "center",
            transition: "opacity 0.2s ease, transform 0.15s ease, background 0.15s ease",
        });
        btn.onmouseenter = () => {
            btn.style.background = "#F3F4F6";
            btn.style.transform = "translateY(1px)";
        };
        btn.onmouseleave = () => {
            btn.style.background = "#FFFFFF";
            btn.style.transform = "translateY(0)";
        };
        btn.onclick = () => {
            const scroller = getScroller();
            scroller.scrollTo({ top: scroller.scrollHeight, behavior: "smooth" });
        };
        doc.body.appendChild(btn);
    }

    const scroller = getScroller();
    const toggleVisibility = () => {
        const distanceFromBottom =
            scroller.scrollHeight - scroller.scrollTop - scroller.clientHeight;
        btn.style.opacity = distanceFromBottom > 120 ? "1" : "0.45";
    };
    scroller.removeEventListener("scroll", toggleVisibility);
    scroller.addEventListener("scroll", toggleVisibility, { passive: true });
    toggleVisibility();

    // Đặt thuộc tính readonly cho ô input trong selectbox để không gõ chữ được
    doc.querySelectorAll('[data-testid="stSelectbox"] input').forEach((el) => {
        el.setAttribute("readonly", "true");
    });
})();
</script>
"""
components.html(SCROLL_BUTTON_JS, height=0, width=0)

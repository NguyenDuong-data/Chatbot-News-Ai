"""Cấu hình nguồn dữ liệu và tham số thu thập cho Data & AI Knowledge Hub."""

import os
from pathlib import Path

from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent.parent
load_dotenv(BASE_DIR / ".env")

RAW_DATA_DIR = BASE_DIR / "data" / "raw"
DB_PATH = BASE_DIR / "data" / "knowledge.db"
# Lưu ChromaDB ở thư mục cục bộ không dấu (tránh lỗi OneDrive/đường dẫn tiếng Việt trên Windows)
CHROMA_DIR = (
    Path(os.getenv("LOCALAPPDATA", str(BASE_DIR / "data")))
    / "data_ai_knowledge_hub"
    / "chroma_db"
)
LOGS_DIR = BASE_DIR / "data" / "logs"
LOG_FILE = LOGS_DIR / "app.log"

# Cấu hình tự động hóa (Automation)
SCHEDULE_INTERVAL_HOURS = 6
MAX_RETRY_COUNT = 3

# Cấu hình NLP & RAG
CHUNK_SIZE = 800
CHUNK_OVERLAP = 120
TOP_K_RESULTS = 4

# API Key LLM (tùy chọn — để trống vẫn chạy tìm kiếm cục bộ bình thường)
GEMINI_API_KEY = os.getenv("GEMINI_API_KEY", "").strip()
GEMINI_MODEL = os.getenv("GEMINI_MODEL", "gemini-3.5-flash-lite").strip()
OPENAI_API_KEY = os.getenv("OPENAI_API_KEY", "").strip()

# Timeout & User-Agent giúp tránh treo kết nối và tuân thủ yêu cầu của GitHub/arXiv API
REQUEST_TIMEOUT = 15
USER_AGENT = "DataAIKnowledgeHub/0.1 (learning-project)"

# 1. Nguồn theo dõi phiên bản thư viện mã nguồn mở (GitHub Releases API)
GITHUB_REPOS = [
    "langchain-ai/langchain",
    "pandas-dev/pandas",
    "pytorch/pytorch",
]

# 2. Nguồn tin tức & bài viết chuyên ngành (RSS Feeds)
RSS_FEEDS = [
    {
        "name": "Hugging Face Blog",
        "url": "https://huggingface.co/blog/feed.xml",
    },
    {
        "name": "OpenAI News",
        "url": "https://openai.com/news/rss.xml",
    },
    {
        "name": "Google AI Blog",
        "url": "https://blog.google/technology/ai/rss/",
    },
    {
        "name": "TechCrunch AI",
        "url": "https://techcrunch.com/category/artificial-intelligence/feed/",
    },
    {
        "name": "KDnuggets",
        "url": "https://www.kdnuggets.com/feed/",
    },
    {
        "name": "VnExpress Số hóa",
        "url": "https://vnexpress.net/rss/so-hoa.rss",
    },
    {
        "name": "Viblo AI",
        "url": "https://viblo.asia/rss/tags/artificial-intelligence.rss",
    },
]

# 3. Nguồn paper nghiên cứu AI/ML (arXiv API)
# Bật True nếu muốn lấy thêm paper từ arXiv (đôi khi server arXiv phản hồi chậm)
ENABLE_ARXIV = False
ARXIV_API_URL = "https://export.arxiv.org/api/query"
ARXIV_QUERY = "cat:cs.AI OR cat:cs.LG"

# Số lượng bài tối đa lấy mỗi lần test cho từng nguồn
DEFAULT_LIMIT = 5

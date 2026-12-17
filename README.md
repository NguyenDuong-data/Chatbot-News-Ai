# Data & AI Knowledge Hub

Một trợ lý **Chatbot hỏi đáp & cập nhật tin tức Data/AI tự động** chạy ngay trên máy tính cá nhân của bạn.

## Dự án này làm được gì?

- **Tự động thu thập tin mới mỗi ngày** từ 10 nguồn uy tín (cả tiếng Việt lẫn quốc tế: *VnExpress Số hóa, Viblo AI, OpenAI, Google AI, Hugging Face, TechCrunch, KDnuggets* và các bản cập nhật thư viện *PyTorch, Pandas, LangChain*).
- **Tự làm sạch & chống trùng lặp**, lưu gọn vào cơ sở dữ liệu ngay trên máy (không cần cài server phức tạp).
- **Hỏi đáp bằng tiếng Việt qua giao diện Web:** Bạn chỉ cần gõ câu hỏi (ví dụ *"Gần đây có tin AI gì nổi bật?"* hoặc *"Pandas 3.1.0 có gì mới?"*), chatbot sẽ tự tổng hợp và trả lời bằng tiếng Việt kèm nguồn.

---

## Hướng dẫn cài đặt & chạy (Cho người mới — chỉ 2 bước!)

### Cách dễ nhất (Khuyên dùng cho Windows — KHÔNG CẦN cài sẵn Python hay `uv`)
1. Bấm nút màu xanh **`<> Code`** ở góc trên trang này → chọn **Download ZIP** → giải nén ra thư mục trên máy.
2. Mở thư mục vừa giải nén và **nhấp đúp chuột vào file `start.bat`** *(trên Mac/Linux chạy `./start.sh`)*.

**Mọi thứ sẽ tự động diễn ra:**
1. Nếu máy chưa có `uv` (hoặc Python), `start.bat` sẽ **tự động tải và cài đặt**.
2. Tự cài toàn bộ thư viện của dự án.
3. Tự thu thập tin tức Data & AI lần đầu và mở giao diện **Web Chatbot** tại **`http://localhost:8501`**.

*(Mẹo: Nếu lần đầu chạy màn hình hỏi nhập email của Streamlit, cứ **để trống rồi bấm Enter** để bỏ qua).*

---

### Cách 2: Chạy bằng dòng lệnh (nếu đã dùng Git & Terminal)
```powershell
git clone https://github.com/NguyenDuong-data/Chatbot-News-Ai.git
cd Chatbot-News-Ai
.\start.bat
```
*(Hoặc nếu máy đã cài sẵn `uv`: chạy thẳng `uv run python run.py`).*

---

### Bước 3 (Tùy chọn): Bật AI trả lời mượt bằng tiếng Việt
Không cần API key bạn vẫn dùng được ngay (chế độ tìm kiếm cục bộ). Nếu muốn **Google Gemini AI** đọc tin tiếng Anh rồi dịch & trả lời tự nhiên bằng tiếng Việt:

1. Vào https://aistudio.google.com/apikey → đăng nhập Gmail → bấm **Create API key** → bấm **Copy**.
2. Tạo file tên `.env` ở thư mục gốc dự án (hoặc chạy `copy .env.example .env`).
3. Mở file `.env` và dán chìa khóa của bạn vào dòng đầu tiên (không có dấu cách, không ngoặc kép):
   ```text
   GEMINI_API_KEY=dan_api_key_cua_ban_vao_day
   OPENAI_API_KEY=
   ```
4. Lưu file (`Ctrl + S`), tắt web cũ (`Ctrl + C` trong Terminal) rồi chạy lại `uv run python run.py`.

---

## Các lệnh hay dùng

| Lệnh | Khi nào dùng? |
| :--- | :--- |
| `uv run python run.py` | Mở giao diện Web Chatbot *(tự tải dữ liệu nếu máy chưa có)* |
| `uv run python run.py update` | Tải thêm tin tức & bản cập nhật mới nhất về máy |
| `uv run python run.py schedule` | Để chương trình tự động cập nhật định kỳ mỗi 6 giờ |
| `uv run python run.py retry` | Chạy lại các nguồn tin từng bị lỗi mạng trước đó |
| `uv run python run.py chat --port 8502` | Mở web ở cổng khác nếu cổng `8501` đang bận |

---

## Muốn thêm trang tin hoặc thư viện mới?
Mở file **`src/config.py`**:
- Thêm thư viện GitHub vào danh sách `GITHUB_REPOS` (ví dụ: `"scikit-learn/scikit-learn"`).
- Thêm trang tin RSS vào danh sách `RSS_FEEDS`.
- Sau đó chạy `uv run python run.py update` (hoặc bấm nút **↻ Cập nhật dữ liệu mới** ngay trên web).

---

## Cấu trúc dự án (chia theo 4 bước)

```text
Chatbot-News-Ai/
├── start.bat                       # Nhấp đúp để tự cài uv & chạy ngay (Windows)
├── start.sh                        # Chạy tự động trên Mac / Linux
├── run.py                          # File khởi chạy chính bằng Python
├── pyproject.toml & uv.lock        # Danh sách thư viện của dự án
├── .env.example                    # File mẫu để điền API key AI
├── src/
│   ├── config.py                   # Danh sách nguồn tin & cấu hình
│   ├── step1_collection/           # Bước 1: Lấy tin từ API, RSS và cào Web
│   ├── step2_etl_db/               # Bước 2: Làm sạch văn bản, chống trùng & lưu SQLite
│   ├── step3_automation/           # Bước 3: Hẹn giờ chạy tự động, ghi log & thử lại khi lỗi
│   └── step4_rag_ui/               # Bước 4: Tìm kiếm thông minh, gọi AI & giao diện Web
└── tests/                          # Bộ test tự động kiểm tra lỗi code
```

---

## Xử lý nhanh các lỗi thường gặp
- **Báo `uv is not recognized`:** Hãy tắt hẳn cửa sổ Terminal / VS Code rồi mở lại sau khi cài `uv`.
- **Báo `Port 8501 is not available`:** Đã có 1 trang web đang chạy sẵn ở cổng `8501`. Chạy lệnh `uv run python run.py chat --port 8502` để mở ở cổng `8502`.
- **Muốn kiểm tra chất lượng code (dành cho lập trình viên):**
  ```powershell
  uv run pytest -v
  uvx ruff check .
  uvx basedpyright
  ```

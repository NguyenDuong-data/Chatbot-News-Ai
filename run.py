"""Điểm khởi chạy duy nhất cho Data & AI Knowledge Hub.

Cách dùng nhanh nhất (chỉ 1 lệnh sau khi clone từ GitHub):
    uv run python run.py            # Tự kiểm tra dữ liệu (cào lần đầu nếu trống) rồi mở Web Chatbot

Các lệnh khác:
    uv run python run.py update     # Thu thập, làm sạch, lưu SQLite và cập nhật RAG
    uv run python run.py chat       # Mở giao diện Web Chatbot trên trình duyệt
    uv run python run.py schedule   # Chạy tự động định kỳ mỗi 6 giờ
    uv run python run.py retry      # Chạy lại các nguồn bị lỗi trước đó
"""

import argparse
import socket
import subprocess
import sys
from pathlib import Path

from src.step2_etl_db import database
from src.step3_automation import pipeline, scheduler

APP_PATH = Path(__file__).resolve().parent / "src" / "step4_rag_ui" / "app.py"


def _find_available_port(preferred_port: int, max_tries: int = 20) -> int:
    """Tìm cổng trống gần nhất bắt đầu từ preferred_port để tránh lỗi trùng cổng."""
    for port in range(preferred_port, preferred_port + max_tries):
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
            if sock.connect_ex(("127.0.0.1", port)) != 0:
                return port
    return preferred_port


def _ensure_initial_data() -> None:
    """Nếu người dùng mới clone về chưa có dữ liệu trong SQLite thì tự thu thập lần đầu."""
    database.init_db()
    with database.get_connection() as conn:
        count = int(conn.execute("SELECT COUNT(*) FROM articles").fetchone()[0])
    if count == 0:
        print("Chưa có dữ liệu cục bộ — đang tự động thu thập dữ liệu lần đầu...")
        scheduler.scheduled_job()


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Data & AI Knowledge Hub — Khởi chạy nhanh bằng 1 lệnh."
    )
    parser.add_argument(
        "command",
        nargs="?",
        default="chat",
        choices=["update", "chat", "schedule", "retry"],
        help="Lệnh cần chạy (mặc định: chat): chat | update | schedule | retry",
    )
    parser.add_argument(
        "--port",
        type=int,
        default=8501,
        help="Cổng chạy web cho lệnh `chat` (mặc định: 8501).",
    )
    args = parser.parse_args()

    if args.command == "update":
        scheduler.scheduled_job()
        return

    if args.command == "retry":
        pipeline.retry_failed_tasks()
        return

    if args.command == "schedule":
        sys.argv = ["scheduler.py"]
        scheduler.main()
        return

    if args.command == "chat":
        _ensure_initial_data()
        port = _find_available_port(args.port)
        if port != args.port:
            print(f"Cổng {args.port} đang bận, tự động chuyển sang cổng {port}...")
        cmd = [
            sys.executable,
            "-m",
            "streamlit",
            "run",
            str(APP_PATH),
            "--server.port",
            str(port),
        ]
        raise SystemExit(subprocess.call(cmd))


if __name__ == "__main__":
    main()

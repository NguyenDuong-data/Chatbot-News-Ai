"""Bước 3b (Automation): Hẹn giờ chạy pipeline định kỳ và tự chạy lại tác vụ lỗi."""

import argparse
import sys
import time
from pathlib import Path

import schedule

PROJECT_ROOT = Path(__file__).resolve().parent.parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from src import config
from src.step3_automation import pipeline
from src.step3_automation.logger import get_logger

logger = get_logger("scheduler")


def scheduled_job() -> None:
    """Một chu kỳ chạy tự động: thu thập dữ liệu mới -> chạy lại các tác vụ từng lỗi."""
    logger.info("========== BẮT ĐẦU CHU KỲ TỰ ĐỘNG ==========")
    try:
        pipeline.run_pipeline()
        pipeline.retry_failed_tasks()
    except Exception as exc:  # noqa: BLE001 — giữ scheduler sống qua mọi lỗi đột xuất
        logger.error("Chu kỳ tự động kết thúc với lỗi: %s", exc)
    logger.info("========== KẾT THÚC CHU KỲ TỰ ĐỘNG ==========")


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Bộ lập lịch tự động cho Data & AI Knowledge Hub."
    )
    parser.add_argument(
        "--once",
        action="store_true",
        help="Chạy ngay 1 chu kỳ rồi thoát (tiện để test hoặc gắn vào Windows Task Scheduler).",
    )
    parser.add_argument(
        "--retry-only",
        action="store_true",
        help="Chỉ chạy lại các tác vụ đang lỗi trong bảng failed_tasks rồi thoát.",
    )
    args = parser.parse_args()

    if args.retry_only:
        pipeline.retry_failed_tasks()
        return

    if args.once:
        scheduled_job()
        return

    # Chạy ngay 1 lần lúc khởi động, sau đó lặp lại định kỳ mỗi N giờ
    logger.info(
        "Khởi động Scheduler: tự động cập nhật mỗi %d giờ (bấm Ctrl+C để dừng).",
        config.SCHEDULE_INTERVAL_HOURS,
    )
    scheduled_job()
    schedule.every(config.SCHEDULE_INTERVAL_HOURS).hours.do(scheduled_job)

    try:
        schedule.run_pending()
        time.sleep(30)
    except KeyboardInterrupt:
        logger.info("Đã dừng Scheduler theo yêu cầu người dùng.")


if __name__ == "__main__":
    main()

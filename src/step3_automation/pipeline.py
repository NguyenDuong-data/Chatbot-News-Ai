"""Chạy trọn luồng Bước 1 + 2 + 3: Thu thập -> ETL -> SQLite -> Logging & Retry lỗi."""

import sys
from pathlib import Path

# Đảm bảo chạy trực tiếp file vẫn tìm thấy config và src
PROJECT_ROOT = Path(__file__).resolve().parent.parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from src import config
from src.step1_collection import collector
from src.step2_etl_db import database, etl
from src.step3_automation.logger import get_logger
from src.step4_rag_ui import rag

logger = get_logger("pipeline")


def run_pipeline(limit_per_source: int = config.DEFAULT_LIMIT) -> dict[str, int]:
    """Thực thi toàn bộ luồng thu thập, làm sạch, lưu trữ và ghi nhận lỗi."""
    database.init_db()
    stats = {"inserted": 0, "updated": 0, "skipped": 0}
    items_fetched = 0

    try:
        logger.info("=== [1/3] Bắt đầu thu thập dữ liệu (API / RSS / Web) ===")
        raw_items, errors = collector.collect_with_errors(
            limit_per_source=limit_per_source
        )
        items_fetched = len(raw_items)
        collector.save_raw_snapshot(raw_items)

        for err in errors:
            database.record_failed_task(
                source_name=err["source_name"],
                source_type=err["source_type"],
                target_url=err["target_url"],
                error_message=err["error_message"],
            )
            logger.warning(
                "Đã ghi nhận tác vụ lỗi vào failed_tasks: %s", err["target_url"]
            )

        logger.info(
            "=== [2/3] ETL làm sạch & chuẩn hóa (%d mục thô) ===", items_fetched
        )
        clean_items = etl.run_etl(raw_items)
        logger.info(
            "Sau khi làm sạch và lọc trùng đợt chạy: %d mục hợp lệ.", len(clean_items)
        )

        logger.info("=== [3/3] Lưu vào cơ sở dữ liệu SQLite ===")
        stats = database.save_articles(clean_items)
        run_status = "partial_success" if errors else "success"
        error_summary = f"{len(errors)} nguồn lỗi" if errors else ""
        database.log_run(
            status=run_status,
            items_fetched=items_fetched,
            stats=stats,
            error_message=error_summary,
        )

        logger.info(
            "Kết quả lưu DB: thêm mới=%d, cập nhật=%d, bỏ qua trùng=%d (trạng thái=%s)",
            stats["inserted"],
            stats["updated"],
            stats["skipped"],
            run_status,
        )

        logger.info("=== [4/4] Cập nhật chỉ mục tìm kiếm RAG (ChromaDB) ===")
        rag.build_index()
        return stats
    except Exception as exc:
        logger.exception("Pipeline gặp lỗi nghiêm trọng")
        database.log_run(
            status="error",
            items_fetched=items_fetched,
            stats=stats,
            error_message=str(exc),
        )
        raise


def retry_failed_tasks(limit_per_source: int = config.DEFAULT_LIMIT) -> dict[str, int]:
    """Quét bảng failed_tasks và thử chạy lại các tác vụ đang ở trạng thái 'pending'."""
    database.init_db()
    pending = database.get_pending_failed_tasks()
    summary = {"checked": len(pending), "resolved": 0, "still_failed": 0}

    if not pending:
        logger.info("Không có tác vụ lỗi nào đang chờ chạy lại.")
        return summary

    logger.info("Bắt đầu chạy lại %d tác vụ lỗi đang chờ...", len(pending))
    for task in pending:
        logger.info(
            "Thử lại task #%d (%s | lần %d): %s",
            task["id"],
            task["source_type"],
            task["retry_count"] + 1,
            task["target_url"],
        )
        raw_items, err = collector.retry_single_task(task, limit=limit_per_source)
        if err:
            database.increment_failed_task_retry(task["id"], err)
            summary["still_failed"] += 1
            logger.warning("Task #%d vẫn lỗi: %s", task["id"], err)
            continue

        clean_items = etl.run_etl(raw_items)
        database.save_articles(clean_items)
        database.mark_failed_task_resolved(task["id"])
        summary["resolved"] += 1
        logger.info(
            "Task #%d đã chạy lại thành công (%d mục).", task["id"], len(clean_items)
        )

    return summary


if __name__ == "__main__":
    run_pipeline()
    retry_failed_tasks()

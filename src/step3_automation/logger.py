"""Bước 3a: Cấu hình ghi log ra cả màn hình (console) lẫn file logs/app.log."""

import logging
from logging.handlers import RotatingFileHandler

from src import config


def get_logger(name: str) -> logging.Logger:
    """Tạo hoặc lấy logger chuẩn ghi ra console và file logs/app.log."""
    logger = logging.getLogger(name)
    if logger.handlers:
        return logger

    logger.setLevel(logging.INFO)
    config.LOGS_DIR.mkdir(parents=True, exist_ok=True)

    formatter = logging.Formatter(
        fmt="%(asctime)s | %(levelname)-7s | %(name)s | %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S",
    )

    # Ghi ra file (tự động xoay vòng khi file vượt quá 2MB, giữ tối đa 3 bản sao lưu)
    file_handler = RotatingFileHandler(
        config.LOG_FILE,
        maxBytes=2 * 1024 * 1024,
        backupCount=3,
        encoding="utf-8",
    )
    file_handler.setFormatter(formatter)

    # In song song ra màn hình Terminal/VS Code
    console_handler = logging.StreamHandler()
    console_handler.setFormatter(formatter)

    logger.addHandler(file_handler)
    logger.addHandler(console_handler)
    logger.propagate = False
    return logger

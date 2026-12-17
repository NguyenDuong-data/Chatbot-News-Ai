#!/usr/bin/env bash
set -e

cd "$(dirname "$0")"

echo "=================================================="
echo "  DATA & AI KNOWLEDGE HUB - KHỞI CHẠY TỰ ĐỘNG"
echo "=================================================="

if ! command -v uv >/dev/null 2>&1; then
  if [ -x "$HOME/.local/bin/uv" ]; then
    export PATH="$HOME/.local/bin:$PATH"
  else
    echo "[1/2] Máy chưa có uv — đang tự động cài đặt uv..."
    curl -LsSf https://astral.sh/uv/install.sh | sh
    export PATH="$HOME/.local/bin:$PATH"
  fi
fi

echo "[2/2] Đang khởi động Data & AI Knowledge Hub..."
uv run python run.py

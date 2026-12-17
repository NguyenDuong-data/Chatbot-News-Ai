# Project Agent Rules

After making any Python code changes in this project, always run all 3 quality checks and fix any issues before finishing:

1. **Unit tests:** `uv run pytest -v`
2. **Lint & coding patterns:** `uvx ruff check .`
3. **Static type check:** `uvx basedpyright`

Use `uv` for all dependency management (`uv add`, `uv sync`, `uv run`).

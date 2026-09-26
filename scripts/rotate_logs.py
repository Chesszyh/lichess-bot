#!/usr/bin/env python3
"""Rotate live bot logs without restarting the bot, retaining at most 500 MB."""
from pathlib import Path
import shutil

LOG_DIRECTORY = Path(__file__).resolve().parents[1] / "lichess_bot_auto_logs"
FILE_LIMIT = 50_000_000
TOTAL_LIMIT = 500_000_000
BACKUP_COUNT = 3
LIVE_NAMES = {"run.log", "lichess-bot.log"}


def rotate_file(path: Path, limit: int) -> None:
    """Keep the latest log segment and truncate the inode held by the writer."""
    path.with_name(f"{path.name}.{BACKUP_COUNT}").unlink(missing_ok=True)
    for number in range(BACKUP_COUNT - 1, 0, -1):
        previous = path.with_name(f"{path.name}.{number}")
        if previous.exists():
            previous.replace(path.with_name(f"{path.name}.{number + 1}"))
    with path.open("rb") as source, path.with_name(f"{path.name}.1").open("wb") as target:
        source.seek(max(0, path.stat().st_size - limit))
        shutil.copyfileobj(source, target)
    # Append-mode writers keep using this inode; unlinking would not release its space.
    with path.open("r+b") as target:
        target.truncate(0)


def rotate_logs(directory: Path, file_limit: int = FILE_LIMIT, total_limit: int = TOTAL_LIMIT) -> None:
    """Rotate oversized live logs and discard oldest archives above the budget."""
    for name in sorted(LIVE_NAMES):
        path = directory / name
        if path.exists() and path.stat().st_size >= file_limit:
            rotate_file(path, file_limit)
    logs = [path for path in directory.iterdir()
            if path.is_file() and (".log" in path.name or path.name.endswith(".out"))]
    total = sum(path.stat().st_size for path in logs)
    archives = sorted((path for path in logs if path.name not in LIVE_NAMES), key=lambda path: path.stat().st_mtime)
    for path in archives:
        if total <= total_limit:
            break
        total -= path.stat().st_size
        path.unlink()


if __name__ == "__main__":
    rotate_logs(LOG_DIRECTORY)

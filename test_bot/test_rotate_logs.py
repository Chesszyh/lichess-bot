"""Tests for live log rotation and the shared retention budget."""
from pathlib import Path

from scripts.rotate_logs import rotate_logs


def test_rotate_logs__preserves_live_inode_and_latest_segment(tmp_path: Path) -> None:
    """An already-open append writer continues logging after rotation."""
    path = tmp_path / "run.log"
    path.write_bytes(b"old-log-latest")
    inode = path.stat().st_ino
    with path.open("ab") as writer:
        rotate_logs(tmp_path, file_limit=6, total_limit=30)
        writer.write(b"new")
    assert path.stat().st_ino == inode
    assert path.read_bytes() == b"new"
    assert (tmp_path / "run.log.1").read_bytes() == b"latest"


def test_rotate_logs__prunes_archives_and_preserves_non_logs(tmp_path: Path) -> None:
    """The budget covers both log streams without deleting runtime metadata."""
    (tmp_path / "run.log").write_bytes(b"live")
    (tmp_path / "lichess-bot.log").write_bytes(b"live")
    (tmp_path / "lichess-bot.log.2026-09-20").write_bytes(b"x" * 20)
    (tmp_path / "launchd.stdout.log").write_bytes(b"x" * 20)
    (tmp_path / "bot.pid").write_text("123")
    rotate_logs(tmp_path, file_limit=10, total_limit=10)
    assert (tmp_path / "run.log").read_bytes() == b"live"
    assert (tmp_path / "lichess-bot.log").read_bytes() == b"live"
    assert (tmp_path / "bot.pid").read_text() == "123"
    assert sum(path.stat().st_size for path in tmp_path.iterdir() if ".log" in path.name) <= 10

"""Coordinate clients of a shared local daemon across GENESIS worktrees."""

import os
from contextlib import contextmanager
from pathlib import Path
from tempfile import gettempdir


@contextmanager
def exclusive_inference():
    """Hold an advisory OS lock. Kernel cleanup also covers a killed worker."""
    path = (
        Path(gettempdir()) / f"genesis-ollama-{getattr(os, 'getuid', lambda: 0)()}.lock"
    )
    fd = os.open(path, os.O_RDWR | os.O_CREAT | getattr(os, "O_NOFOLLOW", 0), 0o600)
    try:
        try:
            if os.name == "nt":
                import msvcrt

                msvcrt.locking(fd, msvcrt.LK_NBLCK, 1)
            else:
                import fcntl

                fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except (BlockingIOError, PermissionError) as exc:
            raise RuntimeError(
                "Another GENESIS process is using native inference. Resume when it is idle."
            ) from exc
        yield
    finally:
        # Never unlink the path. A new inode would allow simultaneous holders.
        os.close(fd)

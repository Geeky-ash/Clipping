"""Minimal Windows compatibility shim for POSIX fcntl.flock used by OpenShorts."""

from __future__ import annotations

import os
import threading
from types import SimpleNamespace

LOCK_SH = 1
LOCK_EX = 2
LOCK_NB = 4
LOCK_UN = 8

_LOCK_GUARD = threading.Lock()
_HELD: dict[tuple[int, int], threading.RLock] = {}


def _fd_num(fd) -> int:
    return fd if isinstance(fd, int) else fd.fileno()


def flock(fd, operation: int) -> None:
    """Best-effort Windows lock for same-host advisory file locks."""
    num = _fd_num(fd)
    try:
        st = os.fstat(num)
        key = (st.st_dev, st.st_ino)
    except OSError:
        key = (0, num)

    with _LOCK_GUARD:
        lock = _HELD.setdefault(key, threading.RLock())

    if operation & LOCK_UN:
        try:
            lock.release()
        except RuntimeError:
            pass
        return

    blocking = not bool(operation & LOCK_NB)
    acquired = lock.acquire(blocking=blocking)
    if not acquired:
        raise BlockingIOError(11, "Resource temporarily unavailable")

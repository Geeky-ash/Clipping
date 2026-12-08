"""Minimal Windows compatibility shim for POSIX resource module used by OpenShorts."""

from __future__ import annotations

import time
from types import SimpleNamespace

RLIMIT_NOFILE = 7
RLIM_INFINITY = -1
RUSAGE_SELF = 0
RUSAGE_CHILDREN = -1

_START = time.process_time()


def getrlimit(resource_id: int) -> tuple[int, int]:
    return (8192, 8192)


def setrlimit(resource_id: int, limits: tuple[int, int]) -> None:
    return None


def getrusage(who: int) -> SimpleNamespace:
    t = time.process_time() if who == RUSAGE_SELF else 0.0
    return SimpleNamespace(ru_utime=t, ru_stime=0.0, ru_maxrss=0)

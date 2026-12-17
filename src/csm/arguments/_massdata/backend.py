"""MassData 后端选择：加载随包共享核心二进制，没有对应二进制时使用进程内环形缓冲区。"""

import threading

from . import native
from .store import LocalStore

_lock = threading.Lock()
_store = None


def _select_store():
    shared = native.load_store()
    if shared is not None:
        return shared
    return LocalStore()


def get_store():
    """返回当前进程使用的 MassData 后端（首次调用时确定）。"""
    global _store
    if _store is None:
        with _lock:
            if _store is None:
                _store = _select_store()
    return _store

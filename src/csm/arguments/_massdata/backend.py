"""MassData 后端选择：加载随包共享核心二进制，缺失或加载失败时回退到进程内环形缓冲区。

环境变量 `CSM_MASSDATA_BACKEND` 选择后端：

- `auto`（默认）：有对应二进制时使用共享核心；没有对应二进制或加载失败时使用进程内环形缓冲区，
  加载失败发出 `RuntimeWarning`
- `native`：必须使用共享核心，没有对应二进制或加载失败时抛 `ArgumentFormatError`
- `local`：直接使用进程内环形缓冲区，不加载共享核心
"""

import os
import threading
import warnings

from ..errors import ArgumentFormatError
from . import native
from .store import LocalStore

#: 后端选择环境变量
_BACKEND_ENV = "CSM_MASSDATA_BACKEND"

_lock = threading.Lock()
_store = None


def _requested_backend():
    value = os.environ.get(_BACKEND_ENV, "auto").strip().lower()
    if value not in ("auto", "native", "local"):
        raise ArgumentFormatError(
            "%s 必须是 auto、native 或 local，当前为 %r" % (_BACKEND_ENV, value))
    return value


def _select_store():
    mode = _requested_backend()
    if mode == "local":
        return LocalStore()
    try:
        shared = native.load_store()
    except ArgumentFormatError as exc:
        if mode == "native":
            raise
        warnings.warn(
            "MassData 共享核心不可用，已回退到进程内环形缓冲区（不具备跨进程共享能力）: %s；"
            "设置 %s=native 可改为报错" % (exc, _BACKEND_ENV),
            RuntimeWarning,
            stacklevel=2,
        )
        return LocalStore()
    if shared is not None:
        return shared
    if mode == "native":
        raise ArgumentFormatError("当前平台没有随包的 MassData 共享核心二进制")
    return LocalStore()


def get_store():
    """返回当前进程使用的 MassData 后端（首次调用时确定）。"""
    global _store
    if _store is None:
        with _lock:
            if _store is None:
                _store = _select_store()
    return _store

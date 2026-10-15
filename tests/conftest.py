"""pytest 共享配置：源码未安装时把 `src` 加入导入路径，并固定测试会话时区。"""

import ctypes
import datetime
import os
import sys
import time

_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
_SRC = os.path.join(_ROOT, "src")
if os.path.isdir(_SRC) and _SRC not in sys.path:
    sys.path.insert(0, _SRC)

_TEST_TIMEZONE = "CST-8"
_TEST_OFFSET = datetime.timedelta(hours=8)


def _pin_test_timezone():
    """把会话时区固定为 UTC+8。

    带格式串的时间文本按本机时区解释（`docs/argument-encoding.md`），而 LabVIEW 实测样本在
    UTC+8 上录制：时区不定，样本断言就会随宿主机时区在红/绿之间摆动。
    写成 POSIX 形式的 `CST-8`——Windows 的 CRT 认不出 `Asia/Shanghai` 这类时区名。
    """
    os.environ["TZ"] = _TEST_TIMEZONE
    if hasattr(time, "tzset"):
        time.tzset()
    else:
        # Windows 没有 `time.tzset`，并且 CRT 会缓存 TZ，要显式触发重读。
        for library in ("ucrtbase", "msvcrt"):
            try:
                ctypes.CDLL(library)._tzset()
                break
            except (OSError, AttributeError):
                continue
    if datetime.datetime.now().astimezone().utcoffset() != _TEST_OFFSET:
        raise RuntimeError("测试会话时区未能固定为 %s" % _TEST_TIMEZONE)


_pin_test_timezone()

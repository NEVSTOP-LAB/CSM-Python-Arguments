"""CSM Python 参数编解码。

包结构::

    csm.arguments.SafeStr     安全字符串（SAFESTR）
    csm.arguments.ErrorStr    LabVIEW 错误簇参数（ERRSTR）
    csm.arguments.HexStr      variant 二进制参数（HEXSTR）
    csm.arguments.protocol    参数编码类型标记
    csm.arguments.datatypes   LabVIEW 数据类型的 Python 表示
    csm.arguments.variant     variant 二进制格式编解码
    csm.arguments.api         CSM API String 文本编解码

示例::

    from csm.arguments import ErrorStr, HexStr, SafeStr
    from csm.arguments.datatypes import Error

    ErrorStr.encode(Error(True, -1, "文件未找到"))
    HexStr.encode([1, 2, 3])
    SafeStr.make_safe("a,b;c")
"""

from . import datatypes, protocol, variant
from .ErrorStr import decode as decode_error
from .ErrorStr import encode as encode_error
from .HexStr import decode as decode_hexstr
from .HexStr import encode as encode_hexstr
from .SafeStr import make_safe, revert
from .errors import ArgumentFormatError

__all__ = [
    "datatypes", "protocol", "variant",
    "ArgumentFormatError",
    "make_safe", "revert",
    "encode_error", "decode_error",
    "encode_hexstr", "decode_hexstr",
]

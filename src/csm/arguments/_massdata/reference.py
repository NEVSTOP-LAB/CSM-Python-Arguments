"""MassData 引用字符串的解析、格式化与 DataType 字段提取。"""

import re

from ..errors import ArgumentFormatError
from ..protocol import MASSDATA

#: MassData 参数的固定前缀
PREFIX = "<%s>" % MASSDATA

#: 默认缓存容量（字节），与 LabVIEW 侧一致
DEFAULT_CACHE_SIZE = 50000000

#: 缓存容量上限（字节）
MAX_CACHE_SIZE = 1024 * 1024 * 1024

#: 参数字符串缓冲区上限（字节，含结尾 NUL），与共享核心一致
MAX_ARGUMENT_LEN = 256

#: 数据类型标签的兼容参考长度；共享核心不据此截断或拒绝
MAX_DATATYPE_LEN = 128

#: 无符号 64 位整数的十进制上界
UINT64_MAX = (1 << 64) - 1

#: 十进制数字串
_DIGITS = re.compile(r"[0-9]*")

_UINT64_MAX_TEXT = "18446744073709551615"


def _parse_digits(text, pos, field):
    """从 `pos` 起解析一个非负十进制 u64，返回 `(值, 结束位置)`。"""
    match = _DIGITS.match(text, pos)
    if match is None or match.end() == pos:
        raise ArgumentFormatError("MassData 参数的 %s 必须是非负十进制整数" % field)
    digits = match.group(0).lstrip("0") or "0"
    if len(digits) > 20 or (len(digits) == 20 and digits > _UINT64_MAX_TEXT):
        raise ArgumentFormatError("MassData 参数的 %s 超出 64 位无符号整数范围" % field)
    return int(digits), match.end()


def check_argument_length(argument):
    """校验参数字符串在 UTF-8 下不超过缓冲区上限（含结尾 NUL）。"""
    try:
        length = len(argument.encode("utf-8"))
    except UnicodeEncodeError as exc:
        raise ArgumentFormatError("MassData 参数无法编码为 UTF-8: %s" % exc)
    if length >= MAX_ARGUMENT_LEN:
        raise ArgumentFormatError(
            "MassData 参数长度 %d 字节超过上限 %d（含结尾 NUL）" % (length, MAX_ARGUMENT_LEN))


def format_argument(start, size, data_type=None):
    """按 `<MassData>Start:<N>;Size:<N>[;DataType:<T>]` 格式化引用参数。"""
    for name, value in (("Start", start), ("Size", size)):
        if not isinstance(value, int) or isinstance(value, bool) or not 0 <= value <= UINT64_MAX:
            raise ArgumentFormatError("MassData 参数的 %s 超出 64 位无符号整数范围" % name)
    text = "%sStart:%d;Size:%d" % (PREFIX, start, size)
    if data_type is not None:
        if not isinstance(data_type, str):
            raise ArgumentFormatError("MassData 的 DataType 必须是字符串")
        text += ";DataType:" + data_type
    check_argument_length(text)
    return text


def parse_argument(argument):
    """解析 MassData 引用字符串，返回 `(Start, Size)`。

    前缀与字段名区分大小写；`Size` 数字之后的内容不参与解析，与共享核心一致。
    仅负责引用字段，不校验其是否落在当前缓存范围内。
    """
    if not argument.startswith(PREFIX):
        raise ArgumentFormatError("MassData 参数必须以 <%s> 开头" % MASSDATA)
    pos = len(PREFIX)
    if not argument.startswith("Start:", pos):
        raise ArgumentFormatError("MassData 参数缺少 Start 字段")
    pos += len("Start:")
    start, pos = _parse_digits(argument, pos, "Start")
    if pos >= len(argument) or argument[pos] != ";":
        raise ArgumentFormatError("MassData 参数的 Start 之后必须以分号分隔 Size")
    pos += 1
    if not argument.startswith("Size:", pos):
        raise ArgumentFormatError("MassData 参数缺少 Size 字段")
    pos += len("Size:")
    size, _end = _parse_digits(argument, pos, "Size")
    return start, size


def data_type_string(argument):
    """提取第一个 `DataType:` 之后、下一个分号之前的文本；缺失时返回空串。"""
    marker = "DataType:"
    index = argument.find(marker)
    if index < 0:
        return ""
    start = index + len(marker)
    end = argument.find(";", start)
    if end < 0:
        return argument[start:]
    return argument[start:end]

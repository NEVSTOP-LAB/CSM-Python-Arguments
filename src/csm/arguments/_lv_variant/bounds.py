"""variant 解析的边界检查。

数据由 LabVIEW 经 CSM 参数送进来，可能被截断或被人为构造。解析时的每一条长度、计数与
偏移都必须先校验再使用：

- 任何读取都要求落在输入字节串范围内，否则抛 `ArgumentFormatError`；
- 计数按“每个元素至少占多少字节”折算，超出剩余字节一律拒绝，避免超长循环与超大分配；
- 嵌套深度设上限，避免递归过深。

校验只做必要条件的检查，不改变合法数据的解析结果。
"""

import struct

from ..errors import ArgumentFormatError
from . import lvtype as _t

#: 类型嵌套深度上限
MAX_NESTING = 64

#: 变体属性个数上限
MAX_ATTRIBUTES = 1 << 16

#: 空 variant blob 的最短长度（cookie + 记录数 + 一条 4 字节记录 + roots/links + 属性数）
EMPTY_VARIANT_BYTES = 20


def fail(message):
    """抛出参数格式错误。"""
    raise ArgumentFormatError(message)


def check_depth(depth, what="类型"):
    """校验嵌套深度。"""
    if depth > MAX_NESTING:
        fail("%s嵌套超过 %d 层，输入可能被构造" % (what, MAX_NESTING))


def check_available(data, offset, length, what):
    """校验 `[offset, offset + length)` 落在输入范围内。"""
    if offset < 0 or length < 0:
        fail("%s的偏移或长度为负：offset=%d length=%d" % (what, offset, length))
    if offset + length > len(data):
        fail("%s超出输入范围：需要 %d 字节，从偏移 %d 起只剩 %d 字节"
             % (what, length, offset, max(len(data) - offset, 0)))


def check_count(count, unit, remaining, what):
    """校验计数：非负，且按每个元素至少 `unit` 字节折算不超过剩余字节。"""
    if count < 0:
        fail("%s为负：%d" % (what, count))
    if unit > 0 and count * unit > remaining:
        fail("%s过大：声明 %d 个，每个至少 %d 字节，但只剩 %d 字节"
             % (what, count, unit, remaining))


def check_text_length(length, remaining, what):
    """校验变长文本的长度前缀：非负且不超过剩余字节。"""
    if length < 0:
        fail("%s的长度为负：%d" % (what, length))
    if length > remaining:
        fail("%s的长度 %d 超过剩余 %d 字节" % (what, length, remaining))


def unpack(fmt, data, offset, what):
    """按格式读取，越界时抛出 `ArgumentFormatError`。"""
    size = struct.calcsize(fmt)
    check_available(data, offset, size, what)
    try:
        return struct.unpack_from(fmt, data, offset)
    except struct.error as error:  # pragma: no cover - check_available 已覆盖
        fail("读取%s失败：%s" % (what, error))


def min_data_size(lvtype):
    """一个类型的数据区最少占用多少字节。

    用于把“元素个数”折算成字节数，从而在校验计数时不放过超长循环。
    """
    code = lvtype.type_code
    if code == _t.TYPE_NULL:
        return 0
    if code == _t.TYPE_ARRAY:
        return 4 * lvtype.ndims
    if code == _t.TYPE_CLUSTER:
        return sum(min_data_size(ftype) for _, ftype in lvtype.fields)
    if code == _t.TYPE_VARIANT:
        return EMPTY_VARIANT_BYTES
    if code == _t.TYPE_WAVEFORM:
        if lvtype.sub_type == _t.SUBTYPE_TIMESTAMP:
            return 16
        return 16 + 8 + 4 + 1 + 4 + 4 + EMPTY_VARIANT_BYTES
    if code in _t.STRING_LIKE_TYPE_CODES:
        return 4
    if code == _t.TYPE_PATH:
        return 8
    if code in _t.FIXED_DATA_SIZE:
        return _t.FIXED_DATA_SIZE[code]
    return 0


__all__ = [
    "MAX_NESTING", "MAX_ATTRIBUTES", "EMPTY_VARIANT_BYTES",
    "fail", "check_depth", "check_available", "check_count", "check_text_length",
    "unpack", "min_data_size",
]

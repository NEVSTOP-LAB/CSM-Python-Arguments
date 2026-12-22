"""LabVIEW variant type descriptor 的 C API 适配与辅助转换。"""

import struct

from .._c_native import c_api
from ..errors import ArgumentFormatError


FLAG_HAS_NAME = 0x40


def pstring(text):
    """生成 LabVIEW TD 使用的 UTF-8 pstring。"""
    raw = text.encode("utf-8")
    if len(raw) > 0xFF:
        raise ArgumentFormatError("文本过长：%d 字节（上限 255）" % len(raw))
    return bytes([len(raw)]) + raw


def field_type(field_name, ftype):
    """使簇字段的 TD 名称与字段名一致。"""
    if field_name and field_name != ftype.name:
        return ftype.named(field_name)
    return ftype


def build_td(lvtype, record=False, child_indices=()):
    """通过 C 库构造独立类型描述符。"""
    if record:
        return c_api.build_record(lvtype, child_indices)
    if child_indices:
        raise ArgumentFormatError("独立 TD 不接受子记录索引")
    return c_api.build_td(lvtype)


def build_record(lvtype, child_indices=()):
    """生成一条 TD 记录。"""
    return c_api.build_record(lvtype, child_indices)


def build_record_table(lvtype):
    """生成 TD 记录表，返回字节串、根记录索引与记录数。"""
    return c_api.build_record_table(lvtype)


def parse_record_table(data, offset, count):
    """解析 TD 记录表，返回根类型与下一个偏移。"""
    return c_api.parse_record_table(data, offset, count)


def parse_td(data, offset=0, record=False, depth=0):
    """通过 C 库解析独立类型描述符。"""
    if record or depth:
        raise ArgumentFormatError("C 公共 API 仅接受独立类型描述符")
    lvtype, next_offset = c_api.parse_td(data, offset)
    return lvtype, next_offset, []


def td_words(lvtype, record=False):
    """把 C 库生成的类型描述符转换为 I16 字序列。"""
    raw = build_td(lvtype, record=record)
    return [struct.unpack_from(">h", raw, offset)[0]
            for offset in range(0, len(raw), 2)]


def words_to_bytes(words):
    """把 LabVIEW type string 的 I16 字序列转换为字节串。"""
    return b"".join(struct.pack(">H", word & 0xFFFF) for word in words)


__all__ = [
    "FLAG_HAS_NAME", "pstring", "build_td", "build_record", "build_record_table",
    "parse_record_table", "parse_td", "td_words",
    "words_to_bytes", "field_type",
]

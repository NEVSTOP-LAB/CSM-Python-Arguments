"""LabVIEW variant 完整 blob 的编解码。

blob 布局（大端）::

    u32 cookie                ; 恒为 26 00 80 00
    u32 n_records
    TDRecord[n_records]       ; 后序：子记录在前，根记录最后
    u16 n_roots               ; 恒为 1
    u16 n_links               ; 恒为 n_records - 1
    <data>                    ; 长度由根 TD 决定
    u32 n_attributes
    Attribute[n_attributes]   ; u32 名字长度 + 名字字节 + 递归 blob
"""

import struct
import typing

from . import data as _data
from . import lvtype as _t
from . import typedef as _td

#: variant blob 的固定头
COOKIE = b"\x26\x00\x80\x00"


class Variant(typing.NamedTuple):
    """解析后的 variant blob。"""

    #: 根类型
    lvtype: typing.Any
    #: 数据区字节
    data: bytes
    #: 数据区的起始偏移（在输入字节串中）
    data_offset: int
    #: 属性列表 `(名字, blob 字节)`
    attributes: typing.Any
    #: 整个 blob 的字节数
    size: int


def build_blob(value, lvtype=None, attributes=None):
    """把值与类型编码为 variant blob。

    Parameters
    ----------
    value : object
        待编码的值。
    lvtype : LVType, optional
        类型；省略时按 `value` 推导。
    attributes : sequence of (str, bytes), optional
        variant 属性列表；省略时无属性。

    Returns
    -------
    bytes
    """
    if lvtype is None:
        lvtype = _t.infer(value)
    records, _root, count = _td.build_record_table(lvtype)
    payload = _data.encode_data(lvtype, value)
    out = bytearray(COOKIE)
    out += struct.pack(">I", count)
    out += records
    out += struct.pack(">HH", 1, max(count - 1, 0))
    out += payload
    items = list(attributes or ())
    out += struct.pack(">I", len(items))
    for name, blob in items:
        raw = name.encode("utf-8")
        out += struct.pack(">I", len(raw)) + raw + bytes(blob)
    return bytes(out)


def parse_blob(data, offset=0):
    """解析 variant blob。

    Returns
    -------
    Variant
    """
    if data[offset:offset + 4] != COOKIE:
        raise ValueError("not a LabVIEW variant blob: cookie is %s"
                         % data[offset:offset + 4].hex().upper())
    count = struct.unpack_from(">I", data, offset + 4)[0]
    if count == 0:
        raise ValueError("variant blob declares no type records")
    records, pos = _td.parse_record_table(data, offset + 8, count)
    root = records[-1]
    pos += 4  # n_roots / n_links
    length = _data_length(root, data, pos)
    payload = data[pos:pos + length]
    pos += length
    attributes, pos = _parse_attributes(data, pos)
    return Variant(root, payload, pos - length, attributes, pos - offset)


def _data_length(lvtype, data, offset):
    """量出数据区长度：按类型顺序走一遍变长字段。"""
    return _data_end(lvtype, data, offset) - offset


def _data_end(lvtype, data, offset):
    """返回一个值的数据区结束偏移。"""
    code = lvtype.type_code
    if code == _t.TYPE_NULL:
        return offset
    if code == _t.TYPE_ARRAY:
        pos = offset + 4 * lvtype.ndims
        total = 1
        for index in range(lvtype.ndims):
            total *= struct.unpack_from(">i", data, offset + 4 * index)[0]
        for _ in range(total):
            pos = _data_end(lvtype.element, data, pos)
        return pos
    if code == _t.TYPE_CLUSTER:
        pos = offset
        for _, ftype in lvtype.fields:
            pos = _data_end(ftype, data, pos)
        return pos
    if code == _t.TYPE_VARIANT:
        return offset + blob_size(data, offset)
    if code == _t.TYPE_WAVEFORM:
        if lvtype.sub_type == _t.SUBTYPE_TIMESTAMP:
            return offset + 16
        return _waveform_end(lvtype, data, offset)
    if code in (_t.TYPE_STRING, _t.TYPE_PICTURE):
        return offset + 4 + struct.unpack_from(">i", data, offset)[0]
    if code == _t.TYPE_PATH:
        return offset + 8 + struct.unpack_from(">I", data, offset + 4)[0]
    return offset + _t.FIXED_DATA_SIZE[code]


def _waveform_end(lvtype, data, offset):
    pos = offset + 16 + 8
    count = struct.unpack_from(">i", data, pos)[0]
    pos += 4
    for _ in range(count):
        pos = _data_end(lvtype.element, data, pos)
    pos += 1 + 4
    source = struct.unpack_from(">i", data, pos)[0]
    pos += 4 + source
    return pos + blob_size(data, pos)


def blob_size(data, offset):
    """返回从 `offset` 起的一个 variant blob 的字节数。"""
    count = struct.unpack_from(">I", data, offset + 4)[0]
    if count == 0:
        raise ValueError("variant blob declares no type records")
    records, pos = _td.parse_record_table(data, offset + 8, count)
    pos += 4
    length = _data_length(records[-1], data, pos)
    pos += length
    _attributes, pos = _parse_attributes(data, pos)
    return pos - offset


def _parse_attributes(data, offset):
    count = struct.unpack_from(">I", data, offset)[0]
    pos = offset + 4
    attributes = []
    for _ in range(count):
        length = struct.unpack_from(">I", data, pos)[0]
        pos += 4
        name = data[pos:pos + length].decode("utf-8", "surrogateescape")
        pos += length
        size = blob_size(data, pos)
        attributes.append((name, data[pos:pos + size]))
        pos += size
    return attributes, pos


def decode_blob(data, offset=0):
    """解析 variant blob 并解码根值，返回 `(值, 类型, 属性)`。"""
    parsed = parse_blob(data, offset)
    value, _ = _data.decode_data(parsed.lvtype, parsed.data, 0)
    attributes = []
    for name, raw in parsed.attributes:
        item, item_type, _ = decode_blob(raw)
        attributes.append((name, item, item_type))
    return value, parsed.lvtype, attributes


def encode_variant(value, lvtype=None):
    """编码一个值，返回 variant blob。"""
    return build_blob(value, lvtype)


def split_blob(data):
    """拆出 blob 的根类型与数据区，供 `Flattened String To Variant` 使用。"""
    parsed = parse_blob(data)
    return parsed.lvtype, parsed.data


__all__ = [
    "COOKIE", "Variant", "build_blob", "parse_blob", "blob_size",
    "decode_blob", "encode_variant", "split_blob",
]

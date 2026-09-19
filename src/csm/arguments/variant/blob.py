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

解析侧的每一次读取都经 `bounds` 校验：越界、负长度、过大的计数或过深的嵌套一律抛
`ArgumentFormatError`，不会越界读取，也不会因为声明的计数过大而长时间循环。
"""

import struct
import typing

from . import bounds as _bounds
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


def _check_header(data, offset):
    """校验 cookie 与记录数，返回记录条数。"""
    _bounds.check_available(data, offset, 8, "variant 头部")
    if data[offset:offset + 4] != COOKIE:
        _bounds.fail("variant 的 cookie 不是 %s，实际为 %s"
                     % (COOKIE.hex().upper(), data[offset:offset + 4].hex().upper()))
    count = _bounds.unpack(">I", data, offset + 4, "TD 记录数")[0]
    if count == 0:
        _bounds.fail("variant blob 声明的 TD 记录数为 0")
    return count


def _check_roots_links(data, offset, count):
    """校验 `n_roots` / `n_links` 不变量，返回这 4 字节之后的偏移。"""
    roots = _bounds.unpack(">H", data, offset, "n_roots")[0]
    links = _bounds.unpack(">H", data, offset + 2, "n_links")[0]
    if roots != 1:
        _bounds.fail("variant 声明的根个数为 %d，应为 1" % roots)
    if links != count - 1:
        _bounds.fail("variant 声明的链接数为 %d，应为 %d" % (links, count - 1))
    return offset + 4


def parse_blob(data, offset=0):
    """解析 variant blob。

    Parameters
    ----------
    data : bytes
        包含 blob 的字节串。
    offset : int
        blob 起始偏移。

    Returns
    -------
    Variant
        根类型、数据区、数据区偏移、属性列表与 blob 总长度。

    Raises
    ------
    ArgumentFormatError
        cookie 不匹配、记录越界、计数非法或数据区不完整。
    """
    count = _check_header(data, offset)
    records, pos = _td.parse_record_table(data, offset + 8, count)
    root = records[-1]
    pos = _check_roots_links(data, pos, count)
    length = _data_length(root, data, pos)
    data_offset = pos
    payload = data[pos:pos + length]
    pos += length
    attributes, pos = _parse_attributes(data, pos)
    return Variant(root, payload, data_offset, attributes, pos - offset)


def _data_length(lvtype, data, offset, depth=0):
    """量出数据区长度：按类型顺序走一遍变长字段。"""
    return _data_end(lvtype, data, offset, depth) - offset


def _data_end(lvtype, data, offset, depth=0):
    """返回一个值的数据区结束偏移。

    Raises
    ------
    ArgumentFormatError
        读取越界、长度或计数非法、嵌套过深。
    """
    _bounds.check_depth(depth)
    code = lvtype.type_code
    if code == _t.TYPE_NULL:
        return offset
    if code == _t.TYPE_ARRAY:
        pos = offset
        total = 1
        for _ in range(lvtype.ndims):
            dimension = _bounds.unpack(">i", data, pos, "数组维度尺寸")[0]
            if dimension < 0:
                _bounds.fail("数组维度尺寸为负：%d" % dimension)
            total *= dimension
            pos += 4
        element_min = _bounds.min_data_size(lvtype.element)
        if element_min == 0 and total > 0:
            _bounds.fail("数组元素的数据区长度可能为 0，非空数组无法定位")
        _bounds.check_count(total, element_min, len(data) - pos, "数组元素个数")
        for _ in range(total):
            pos = _data_end(lvtype.element, data, pos, depth + 1)
        return pos
    if code == _t.TYPE_CLUSTER:
        pos = offset
        for _, ftype in lvtype.fields:
            pos = _data_end(ftype, data, pos, depth + 1)
        return pos
    if code == _t.TYPE_VARIANT:
        return offset + blob_size(data, offset, depth + 1)
    if code == _t.TYPE_WAVEFORM:
        if lvtype.sub_type == _t.SUBTYPE_TIMESTAMP:
            _bounds.check_available(data, offset, 16, "时间戳数据")
            return offset + 16
        return _waveform_end(lvtype, data, offset, depth)
    if code in (_t.TYPE_STRING, _t.TYPE_PICTURE):
        length = _bounds.unpack(">i", data, offset, "文本长度")[0]
        _bounds.check_text_length(length, len(data) - offset - 4, "文本")
        return offset + 4 + length
    if code == _t.TYPE_PATH:
        rest = _bounds.unpack(">I", data, offset + 4, "路径长度")[0]
        _bounds.check_available(data, offset, 8 + rest, "路径数据")
        return offset + 8 + rest
    size = _t.FIXED_DATA_SIZE[code]
    _bounds.check_available(data, offset, size, "定长数据")
    return offset + size


def _waveform_end(lvtype, data, offset, depth):
    """返回波形数据区的结束偏移。"""
    pos = offset + 16 + 8
    _bounds.check_available(data, offset, 24, "波形头部")
    count = _bounds.unpack(">i", data, pos, "波形元素个数")[0]
    pos += 4
    if count < 0:
        _bounds.fail("波形元素个数为负：%d" % count)
    element_min = _bounds.min_data_size(lvtype.element)
    if element_min == 0 and count > 0:
        _bounds.fail("波形元素的数据区长度可能为 0，非空波形无法定位")
    _bounds.check_count(count, element_min, len(data) - pos, "波形元素个数")
    for _ in range(count):
        pos = _data_end(lvtype.element, data, pos, depth + 1)
    status_pos = pos
    _bounds.check_available(data, status_pos, 1 + 4, "波形的 error 分量")
    pos = status_pos + 1 + 4
    source = _bounds.unpack(">i", data, pos, "波形 error 的描述长度")[0]
    _bounds.check_text_length(source, len(data) - pos - 4, "波形 error 的描述")
    pos += 4 + source
    return pos + blob_size(data, pos, depth + 1)


def blob_size(data, offset, depth=0):
    """返回从 `offset` 起的一个 variant blob 的字节数。

    Raises
    ------
    ArgumentFormatError
        读取越界、计数非法或嵌套过深。
    """
    _bounds.check_depth(depth)
    count = _check_header(data, offset)
    records, pos = _td.parse_record_table(data, offset + 8, count)
    pos = _check_roots_links(data, pos, count)
    pos += _data_length(records[-1], data, pos, depth)
    _attributes, pos = _parse_attributes(data, pos, depth)
    return pos - offset


def _parse_attributes(data, offset, depth=0):
    """解析属性表，返回 `(属性列表, 下一个偏移)`。"""
    _bounds.check_depth(depth)
    count = _bounds.unpack(">I", data, offset, "variant 属性个数")[0]
    if count > _bounds.MAX_ATTRIBUTES:
        _bounds.fail("variant 属性个数 %d 超过上限 %d" % (count, _bounds.MAX_ATTRIBUTES))
    _bounds.check_count(count, 8, len(data) - offset - 4, "variant 属性个数")
    pos = offset + 4
    attributes = []
    for _ in range(count):
        length = _bounds.unpack(">I", data, pos, "属性名长度")[0]
        _bounds.check_text_length(length, len(data) - pos - 4, "属性名")
        pos += 4
        _bounds.check_available(data, pos, length, "属性名")
        name = data[pos:pos + length].decode("utf-8", "surrogateescape")
        pos += length
        size = blob_size(data, pos, depth + 1)
        attributes.append((name, data[pos:pos + size]))
        pos += size
    return attributes, pos


def decode_blob(data, offset=0, depth=0):
    """解析 variant blob 并解码根值，返回 `(值, 类型, 属性)`。

    Raises
    ------
    ArgumentFormatError
        blob 结构非法，或数据区无法按根类型解码。
    """
    _bounds.check_depth(depth)
    parsed = parse_blob(data, offset)
    value, _ = _data.decode_data(parsed.lvtype, parsed.data, 0)
    attributes = []
    for name, raw in parsed.attributes:
        item, item_type, _ = decode_blob(raw, 0, depth + 1)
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

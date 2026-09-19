"""数据类型数据区（data area）的编解码。

数据区为一条平坦的大端字节流，字段顺序与 TD 中子类型/字段的顺序一致，元素之间无对齐填充。

解码侧的每一次读取都经 `bounds` 校验：越界、负长度、过大的计数或过深的嵌套一律抛
`ArgumentFormatError`，不会越界读取，也不会因为声明的计数过大而长时间循环。
"""

import struct

from .. import datatypes
from . import bounds as _bounds
from . import lvtype as _t

_PATH_MAGIC = b"PTH0"


def encode_data(lvtype, value):
    """按类型编码一个值的数据区字节。"""
    code = lvtype.type_code

    if code == _t.TYPE_NULL:
        return b""

    if code == _t.TYPE_BOOLEAN:
        return b"\x01" if value else b"\x00"

    if code in _t.ENUM_TYPE_CODES:
        return struct.pack(_t.NUMERIC_FORMAT[code], int(value))

    if code in _t.NUMERIC_FORMAT:
        if code in (_t.TYPE_CSG, _t.TYPE_CDB):
            value = complex(value)
            return struct.pack(_t.NUMERIC_FORMAT[code], value.real, value.imag)
        return struct.pack(_t.NUMERIC_FORMAT[code], value)

    if code in (_t.TYPE_STRING, _t.TYPE_PICTURE):
        raw = _to_bytes(value)
        return struct.pack(">i", len(raw)) + raw

    if code == _t.TYPE_PATH:
        return _encode_path(value)

    if code == _t.TYPE_ARRAY:
        return _encode_array(lvtype, value)

    if code == _t.TYPE_CLUSTER:
        out = bytearray()
        for index, (fname, ftype) in enumerate(lvtype.fields):
            out += encode_data(ftype, _t.cluster_field(value, index, fname))
        return bytes(out)

    if code == _t.TYPE_VARIANT:
        return _t.variant_blob_bytes(value)

    if code == _t.TYPE_WAVEFORM:
        if lvtype.sub_type == _t.SUBTYPE_TIMESTAMP:
            return _encode_timestamp(value)
        return _encode_waveform(lvtype, value)

    if code == _t.TYPE_REFNUM:
        return struct.pack(">I", int(value) & 0xFFFFFFFF)

    raise ValueError("无法为类型码 0x%02X 编码数据" % code)


def decode_data(lvtype, data, offset=0, depth=0):
    """按类型解码一个值，返回 `(值, 下一个偏移)`。

    Raises
    ------
    ArgumentFormatError
        读取越界、长度或计数非法、嵌套过深。
    """
    _bounds.check_depth(depth)
    code = lvtype.type_code

    if code == _t.TYPE_NULL:
        return None, offset

    if code == _t.TYPE_BOOLEAN:
        _bounds.check_available(data, offset, 1, "布尔值")
        return bool(data[offset]), offset + 1

    if code in _t.ENUM_TYPE_CODES:
        base = _t.NUMERIC_FORMAT[code]
        return _bounds.unpack(base, data, offset, "枚举值")[0], offset + struct.calcsize(base)

    if code in _t.NUMERIC_FORMAT:
        base = _t.NUMERIC_FORMAT[code]
        values = _bounds.unpack(base, data, offset, "数值")
        if code in (_t.TYPE_CSG, _t.TYPE_CDB):
            return complex(values[0], values[1]), offset + struct.calcsize(base)
        return values[0], offset + struct.calcsize(base)

    if code in (_t.TYPE_STRING, _t.TYPE_PICTURE):
        length = _bounds.unpack(">i", data, offset, "文本长度")[0]
        _bounds.check_text_length(length, len(data) - offset - 4, "文本")
        start = offset + 4
        return data[start:start + length].decode("utf-8", "surrogateescape"), start + length

    if code == _t.TYPE_PATH:
        return _decode_path(data, offset)

    if code == _t.TYPE_ARRAY:
        return _decode_array(lvtype, data, offset, depth)

    if code == _t.TYPE_CLUSTER:
        values = []
        for _, ftype in lvtype.fields:
            item, offset = decode_data(ftype, data, offset, depth + 1)
            values.append(item)
        return _cluster_value(lvtype, values), offset

    if code == _t.TYPE_VARIANT:
        from . import blob as _blob
        size = _blob.blob_size(data, offset, depth + 1)
        return data[offset:offset + size], offset + size

    if code == _t.TYPE_WAVEFORM:
        if lvtype.sub_type == _t.SUBTYPE_TIMESTAMP:
            _bounds.check_available(data, offset, 16, "时间戳数据")
            return _decode_timestamp(data, offset), offset + 16
        return _decode_waveform(lvtype, data, offset, depth)

    if code == _t.TYPE_REFNUM:
        return _bounds.unpack(">I", data, offset, "引用号")[0], offset + 4

    raise ValueError("无法为类型码 0x%02X 解码数据" % code)


def _to_bytes(value):
    if value is None:
        return b""
    if isinstance(value, (bytes, bytearray)):
        return bytes(value)
    return str(value).encode("utf-8")


# ---------------------------------------------------------------------------
# Path
# ---------------------------------------------------------------------------


def path_components(text):
    """把路径文本拆分为 LabVIEW 路径分量序列。"""
    if not text:
        return []
    normalized = text.replace("\\", "/")
    parts = []
    if len(normalized) >= 2 and normalized[1] == ":" and normalized[0].isalpha():
        parts.append(normalized[0])
        normalized = normalized[2:]
    for piece in normalized.split("/"):
        if piece:
            parts.append(piece)
    return parts


def components_to_path(components):
    """把 LabVIEW 路径分量序列还原为路径文本。"""
    if not components:
        return ""
    head = components[0]
    rest = components[1:]
    if len(head) == 1 and head.isalpha():
        return head + ":\\" + "\\".join(rest)
    return "/".join(components)


def _encode_path(value):
    components = path_components(value)
    body = struct.pack(">I", len(components))
    for piece in components:
        raw = piece.encode("utf-8", "surrogateescape")
        body += bytes([len(raw)]) + raw
    return _PATH_MAGIC + struct.pack(">I", len(body)) + body


def _decode_path(data, offset):
    """解码路径数据；每一段都校验长度。"""
    _bounds.check_available(data, offset, 8, "路径头")
    if data[offset:offset + 4] != _PATH_MAGIC:
        _bounds.fail("路径数据没有以 'PTH0' 开头")
    rest = _bounds.unpack(">I", data, offset + 4, "路径长度")[0]
    _bounds.check_available(data, offset, 8 + rest, "路径数据")
    end = offset + 8 + rest
    pos = offset + 8
    count = _bounds.unpack(">I", data, pos, "路径分量个数")[0]
    pos += 4
    _bounds.check_count(count, 1, end - pos, "路径分量个数")
    components = []
    for _ in range(count):
        _bounds.check_available(data, pos, 1, "路径分量长度")
        length = data[pos]
        pos += 1
        _bounds.check_available(data, pos, length, "路径分量内容")
        components.append(data[pos:pos + length].decode("utf-8", "surrogateescape"))
        pos += length
    if pos > end:
        _bounds.fail("路径分量越过数据区结尾")
    return components_to_path(components), end


# ---------------------------------------------------------------------------
# Timestamp / Waveform
# ---------------------------------------------------------------------------


def _encode_timestamp(value):
    moment = datatypes.timestamp_of(value)
    return struct.pack(">q", moment.seconds) + struct.pack(">Q", moment.fraction)


def _decode_timestamp(data, offset):
    seconds = struct.unpack_from(">q", data, offset)[0]
    fraction = struct.unpack_from(">Q", data, offset + 8)[0]
    return datatypes.Timestamp(seconds, fraction)


def _encode_waveform(lvtype, value):
    t0, dt, samples, error, attributes = _t.waveform_parts(value)
    out = bytearray(_encode_timestamp(t0))
    out += struct.pack(">d", float(dt))
    out += struct.pack(">i", len(samples))
    for item in samples:
        out += encode_data(lvtype.element, item)
    out += b"\x01" if error.status else b"\x00"
    out += struct.pack(">i", error.code)
    source = error.source.encode("utf-8", "surrogateescape")
    out += struct.pack(">i", len(source)) + source
    out += attributes
    return bytes(out)


def _decode_waveform(lvtype, data, offset, depth):
    """解码波形数据；元素个数与描述长度都先校验。"""
    from . import blob as _blob

    _bounds.check_available(data, offset, 16 + 8 + 4, "波形头部")
    t0 = _decode_timestamp(data, offset)
    offset += 16
    dt = struct.unpack_from(">d", data, offset)[0]
    offset += 8
    count = _bounds.unpack(">i", data, offset, "波形元素个数")[0]
    offset += 4
    if count < 0:
        _bounds.fail("波形元素个数为负：%d" % count)
    element_min = _bounds.min_data_size(lvtype.element)
    if element_min == 0 and count > 0:
        _bounds.fail("波形元素的数据区长度可能为 0，非空波形无法定位")
    _bounds.check_count(count, element_min, len(data) - offset, "波形元素个数")
    samples = []
    for _ in range(count):
        item, offset = decode_data(lvtype.element, data, offset, depth + 1)
        samples.append(item)
    _bounds.check_available(data, offset, 1 + 4, "波形的 error 分量")
    status = bool(data[offset])
    offset += 1
    code = struct.unpack_from(">i", data, offset)[0]
    offset += 4
    length = _bounds.unpack(">i", data, offset, "波形 error 的描述长度")[0]
    offset += 4
    _bounds.check_text_length(length, len(data) - offset, "波形 error 的描述")
    source = data[offset:offset + length].decode("utf-8", "surrogateescape")
    offset += length
    size = _blob.blob_size(data, offset, depth + 1)
    attributes = data[offset:offset + size]
    offset += size
    value = datatypes.Waveform(t0=t0, dt=dt, Y=samples,
                               error=datatypes.Error(status, code, source),
                               attributes=attributes)
    return value, offset


# ---------------------------------------------------------------------------
# Array
# ---------------------------------------------------------------------------


def _checked_shape(data, ndims, top=True):
    """按维数取形状，并校验各分支的维度尺寸一致。

    Parameters
    ----------
    data : object
        待检查的值。
    ndims : int
        声明的维数。
    top : bool
        是否为最外层；只有最外层允许一维数组给出标量。

    Returns
    -------
    list
        从外到内各维的尺寸。

    Raises
    ------
    ArgumentFormatError
        值的嵌套层数与声明的维数不符，或各分支维度尺寸不一致（非矩形）。
    """
    if not isinstance(data, (list, tuple)):
        if ndims <= 1 and top:
            return [0] if data is None else [1]
        _bounds.fail("数组的维数为 %d，但值的嵌套层数不足" % ndims)
    if ndims <= 1:
        return [len(data)]
    if not data:
        return [0] * ndims
    shapes = [_checked_shape(item, ndims - 1, top=False) for item in data]
    first = shapes[0]
    for shape in shapes[1:]:
        if shape != first:
            _bounds.fail("数组不是矩形：各分支的维度尺寸不一致（%r 与 %r）" % (first, shape))
    return [len(data)] + first


def _encode_array(lvtype, value):
    """编码数组数据区；先校验矩形性，避免写出长度与声明维数不符的 blob。"""
    shape = _checked_shape(value, lvtype.ndims)
    out = bytearray()
    for dimension in shape:
        out += struct.pack(">i", dimension)
    for item in _t.flatten_for_ndims(value, lvtype.ndims):
        out += encode_data(lvtype.element, item)
    return bytes(out)


def _decode_array(lvtype, data, offset, depth):
    """解码数组数据区；维度尺寸与元素个数先校验。"""
    shape = []
    for _ in range(lvtype.ndims):
        dimension = _bounds.unpack(">i", data, offset, "数组维度尺寸")[0]
        if dimension < 0:
            _bounds.fail("数组维度尺寸为负：%d" % dimension)
        shape.append(dimension)
        offset += 4
    total = 1
    for dimension in shape:
        total *= dimension
    element_min = _bounds.min_data_size(lvtype.element)
    if element_min == 0 and total > 0:
        _bounds.fail("数组元素的数据区长度可能为 0，非空数组无法定位")
    _bounds.check_count(total, element_min, len(data) - offset, "数组元素个数")
    items = []
    for _ in range(total):
        item, offset = decode_data(lvtype.element, data, offset, depth + 1)
        items.append(item)
    return _reshape(items, shape), offset


def _reshape(items, shape):
    """按各维尺寸把平坦元素列表还原为嵌套列表。"""
    if len(shape) <= 1:
        return list(items)
    stride = 1
    for dimension in shape[1:]:
        stride *= dimension
    if stride == 0:
        return []
    return [_reshape(items[i:i + stride], shape[1:]) for i in range(0, len(items), stride)]


# ---------------------------------------------------------------------------
# Cluster
# ---------------------------------------------------------------------------


def _cluster_value(lvtype, values):
    """按类型信息把字段值组装成 NamedTuple（或 tuple）。"""
    names = [name for name, _ in lvtype.fields]
    if lvtype.py_type is not None:
        return lvtype.py_type(*values)
    if all(names):
        return _t.namedtuple_type(names, "Cluster")(*values)
    return tuple(values)


__all__ = [
    "encode_data", "decode_data", "path_components", "components_to_path",
]

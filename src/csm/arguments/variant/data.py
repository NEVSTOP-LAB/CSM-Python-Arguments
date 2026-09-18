"""数据类型数据区（data area）的编解码。

数据区为一条平坦的大端字节流，字段顺序与 TD 中子类型/字段的顺序一致，元素之间无对齐填充。
"""

import struct

from .. import datatypes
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
        base = _t.NUMERIC_FORMAT[code]
        return struct.pack(base, int(value))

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

    raise ValueError("cannot encode value for type code 0x%02X" % code)


def decode_data(lvtype, data, offset=0):
    """按类型解码一个值，返回 `(值, 下一个偏移)`。"""
    code = lvtype.type_code

    if code == _t.TYPE_NULL:
        return None, offset

    if code == _t.TYPE_BOOLEAN:
        return bool(data[offset]), offset + 1

    if code in _t.ENUM_TYPE_CODES:
        base = _t.NUMERIC_FORMAT[code]
        return struct.unpack_from(base, data, offset)[0], offset + struct.calcsize(base)

    if code in _t.NUMERIC_FORMAT:
        if code in (_t.TYPE_CSG, _t.TYPE_CDB):
            real, imag = struct.unpack_from(_t.NUMERIC_FORMAT[code], data, offset)
            return complex(real, imag), offset + struct.calcsize(_t.NUMERIC_FORMAT[code])
        base = _t.NUMERIC_FORMAT[code]
        return struct.unpack_from(base, data, offset)[0], offset + struct.calcsize(base)

    if code in (_t.TYPE_STRING, _t.TYPE_PICTURE):
        length = struct.unpack_from(">i", data, offset)[0]
        start = offset + 4
        return data[start:start + length].decode("utf-8", "surrogateescape"), start + length

    if code == _t.TYPE_PATH:
        return _decode_path(data, offset)

    if code == _t.TYPE_ARRAY:
        return _decode_array(lvtype, data, offset)

    if code == _t.TYPE_CLUSTER:
        values = []
        for _, ftype in lvtype.fields:
            item, offset = decode_data(ftype, data, offset)
            values.append(item)
        return _cluster_value(lvtype, values), offset

    if code == _t.TYPE_VARIANT:
        from . import blob as _blob
        size = _blob.blob_size(data, offset)
        return data[offset:offset + size], offset + size

    if code == _t.TYPE_WAVEFORM:
        if lvtype.sub_type == _t.SUBTYPE_TIMESTAMP:
            return _decode_timestamp(data, offset), offset + 16
        return _decode_waveform(lvtype, data, offset)

    if code == _t.TYPE_REFNUM:
        return struct.unpack_from(">I", data, offset)[0], offset + 4

    raise ValueError("cannot decode value for type code 0x%02X" % code)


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
    if data[offset:offset + 4] != _PATH_MAGIC:
        raise ValueError("path data does not start with 'PTH0'")
    rest = struct.unpack_from(">I", data, offset + 4)[0]
    end = offset + 8 + rest
    pos = offset + 8
    count = struct.unpack_from(">I", data, pos)[0]
    pos += 4
    components = []
    for _ in range(count):
        length = data[pos]
        pos += 1
        components.append(data[pos:pos + length].decode("utf-8", "surrogateescape"))
        pos += length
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


def _decode_waveform(lvtype, data, offset):
    t0 = _decode_timestamp(data, offset)
    offset += 16
    dt = struct.unpack_from(">d", data, offset)[0]
    offset += 8
    count = struct.unpack_from(">i", data, offset)[0]
    offset += 4
    samples = []
    for _ in range(count):
        item, offset = decode_data(lvtype.element, data, offset)
        samples.append(item)
    status = bool(data[offset])
    offset += 1
    code = struct.unpack_from(">i", data, offset)[0]
    offset += 4
    length = struct.unpack_from(">i", data, offset)[0]
    offset += 4
    source = data[offset:offset + length].decode("utf-8", "surrogateescape")
    offset += length
    from . import blob as _blob
    size = _blob.blob_size(data, offset)
    attributes = data[offset:offset + size]
    offset += size
    value = datatypes.Waveform(t0=t0, dt=dt, Y=samples,
                               error=datatypes.Error(status, code, source),
                               attributes=attributes)
    return value, offset


# ---------------------------------------------------------------------------
# Array
# ---------------------------------------------------------------------------


def _encode_array(lvtype, value):
    shape = _t.array_shape(value, lvtype.ndims)
    if lvtype.ndims == 1 and not isinstance(value, (list, tuple)):
        shape = [1]
    out = bytearray()
    for dimension in shape:
        out += struct.pack(">i", dimension)
    for item in _t.flatten_for_ndims(value, lvtype.ndims):
        out += encode_data(lvtype.element, item)
    return bytes(out)


def _decode_array(lvtype, data, offset):
    shape = []
    for _ in range(lvtype.ndims):
        shape.append(struct.unpack_from(">i", data, offset)[0])
        offset += 4
    total = 1
    for dimension in shape:
        total *= dimension
    items = []
    for _ in range(total):
        item, offset = decode_data(lvtype.element, data, offset)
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
    """按类型信息把字段值组装成 NamedTuple（或 dict）。"""
    names = [name for name, _ in lvtype.fields]
    if lvtype.py_type is not None:
        return lvtype.py_type(*values)
    if all(names):
        return _t.namedtuple_type(names, "Cluster")(*values)
    return tuple(values)


__all__ = [
    "encode_data", "decode_data", "path_components", "components_to_path",
]

"""类型描述符（TD）的编解码。

TD 有独立形式（`Variant To Flattened String` 的 `type string`、数组/簇内联子 TD）与
blob 记录形式（`Flatten To String` 的记录表）两种序列化，差别有两条：

- 数值族（类型码 `0x01..0x1F`）在 blob 记录中于 `type_specific` 之后多 1 个 `00` 字节；
- 容器在 blob 记录中用 `u16` 子记录索引代替内联子 TD。
"""

import struct

from . import lvtype as _t

#: TD 中 `flags` 的“带名字”位
FLAG_HAS_NAME = 0x40


def _inner_cluster(lvtype):
    """返回 0x54 类型在独立 TD 中的内层簇类型。"""
    if lvtype.sub_type == _t.SUBTYPE_TIMESTAMP:
        return _t.LVCluster([("", _t.numeric_of(_t.TYPE_I32)) for _ in range(4)])
    fields = [
        ("t0", _t.TimestampType),
        ("dt", _t.DBL),
        ("Y", _t.LVArray(lvtype.element, 1, "Y")),
        ("error", _t.LVCluster([("status", _t.Boolean), ("code", _t.I32), ("source", _t.String)], "error")),
        ("attributes", _t.Variant),
    ]
    return _t.LVCluster(fields)


def pstring(text):
    """编码 pstring：`u8` 长度 + UTF-8 字节。"""
    raw = text.encode("utf-8")
    if len(raw) > 0xFF:
        raise ValueError("pstring too long: %d bytes" % len(raw))
    return bytes([len(raw)]) + raw


def _u16(value):
    return struct.pack(">H", value)


def _i32(value):
    return struct.pack(">i", value)


def field_type(field_name, ftype):
    """簇字段在 TD 中自带字段名；字段名与子类型自身名字不一致时以字段名为准。"""
    if field_name and field_name != ftype.name:
        return ftype.named(field_name)
    return ftype


def _type_specific(lvtype, record, child_indices):
    """编码 `type_specific` 段。"""
    code = lvtype.type_code
    if code in _t.STRING_LIKE_TYPE_CODES:
        return _i32(-1)
    if code in _t.ENUM_TYPE_CODES:
        out = _u16(len(lvtype.items))
        for item in lvtype.items:
            out += pstring(item)
        return out
    if code == _t.TYPE_ARRAY:
        out = _u16(lvtype.ndims) + _i32(-1) * lvtype.ndims
        if record:
            out += _u16(child_indices[0])
        else:
            out += build_td(lvtype.element)
        return out
    if code == _t.TYPE_CLUSTER:
        out = _u16(len(lvtype.fields))
        if record:
            for index in child_indices:
                out += _u16(index)
        else:
            for field_name, ftype in lvtype.fields:
                out += build_td(field_type(field_name, ftype))
        return out
    if code == _t.TYPE_WAVEFORM:
        out = _u16(lvtype.sub_type)
        if not record:
            out += build_td(_inner_cluster(lvtype))
        return out
    return b""


def build_td(lvtype, record=False, child_indices=()):
    """编码一个 TD。

    Parameters
    ----------
    lvtype : LVType
        待编码的类型。
    record : bool
        True 时按 variant blob 的记录表形式编码，False 时按独立 TD 形式编码。
    child_indices : sequence of int
        blob 记录形式下，子记录在记录表中的下标。

    Returns
    -------
    bytes
    """
    code = lvtype.type_code
    spec = _type_specific(lvtype, record, child_indices)
    # 名字与补齐的判定以“独立形式”的偏移为准；blob 记录在此基础上插入一个字节
    pre_pad = 1 if (lvtype.name and (4 + len(spec)) % 2) else 0
    block = pstring(lvtype.name) if lvtype.name else b""
    logical = 4 + len(spec) + pre_pad + len(block)
    post_pad = 1 if logical % 2 else 0
    insert = b"\x00" if (record and _t.is_numeric_family(code)) else b""
    size = logical + post_pad + len(insert)
    flags = FLAG_HAS_NAME if lvtype.name else 0
    return (_u16(size) + bytes([flags, code]) + spec + insert
            + b"\x00" * pre_pad + block + b"\x00" * post_pad)


def build_record(lvtype, child_indices=()):
    """编码 blob 记录表中的一个记录。"""
    return build_td(lvtype, record=True, child_indices=child_indices)


def _read_pstring(data, offset):
    length = data[offset]
    start = offset + 1
    return data[start:start + length].decode("utf-8", "surrogateescape"), start + length


def _read_name(data, offset, end, flags):
    """按记录/ TD 的结束位置判定名字块，返回 `(name, next_offset)`。"""
    if not (flags & FLAG_HAS_NAME):
        return None, offset
    for skip in (0, 1):
        start = offset + skip
        if start >= end:
            continue
        length = data[start]
        stop = start + 1 + length
        if stop == end or stop == end - 1:
            return data[start + 1:stop].decode("utf-8", "surrogateescape"), stop
    return None, offset


def parse_td(data, offset=0, record=False):
    """解析一个 TD。

    Parameters
    ----------
    data : bytes
        包含 TD 的字节串。
    offset : int
        TD 起始偏移。
    record : bool
        True 时按 blob 记录形式解析（含子记录索引），False 时解析内联子 TD。

    Returns
    -------
    (LVType, int, list)
        类型、下一个偏移、子记录索引列表。
    """
    size = struct.unpack_from(">H", data, offset)[0]
    flags = data[offset + 2]
    code = data[offset + 3]
    end = offset + size
    pos = offset + 4
    children = []
    lvtype = None

    if code in _t.STRING_LIKE_TYPE_CODES:
        pos += 4
        lvtype = _t.LVString(code)
    elif code in _t.ENUM_TYPE_CODES:
        count = struct.unpack_from(">H", data, pos)[0]
        pos += 2
        items = []
        for _ in range(count):
            item, pos = _read_pstring(data, pos)
            items.append(item)
        lvtype = _t.LVEnum(code, items)
    elif code == _t.TYPE_ARRAY:
        ndims = struct.unpack_from(">H", data, pos)[0]
        pos += 2 + 4 * ndims
        element = _t.DBL
        if record:
            index = struct.unpack_from(">H", data, pos)[0]
            pos += 2
            children.append(index)
        else:
            element, pos, _ = parse_td(data, pos)
        lvtype = _t.LVArray(element, ndims)
    elif code == _t.TYPE_CLUSTER:
        count = struct.unpack_from(">H", data, pos)[0]
        pos += 2
        fields = []
        for _ in range(count):
            if record:
                index = struct.unpack_from(">H", data, pos)[0]
                pos += 2
                children.append(index)
                fields.append(("", _t.DBL))
            else:
                ftype, pos, _ = parse_td(data, pos)
                fields.append(("", ftype))
        lvtype = _t.LVCluster(fields)
    elif code == _t.TYPE_WAVEFORM:
        sub_type = struct.unpack_from(">H", data, pos)[0]
        pos += 2
        if record:
            if sub_type == _t.SUBTYPE_TIMESTAMP:
                lvtype = _t.LVTimestamp()
            else:
                lvtype = _t.LVWaveform(_t.DBL)
        else:
            inner, pos, _ = parse_td(data, pos)
            if sub_type == _t.SUBTYPE_TIMESTAMP:
                lvtype = _t.LVTimestamp()
            else:
                lvtype = _t.LVWaveform(_waveform_element(inner))
    elif code == _t.TYPE_VARIANT:
        lvtype = _t.LVVariant()
    elif code in _t.FIXED_DATA_SIZE:
        lvtype = _t.numeric_of(code)
    else:
        raise ValueError("unsupported LabVIEW type code 0x%02X at offset %d" % (code, offset))

    if record and _t.is_numeric_family(code):
        # blob 记录在 type_specific 之后插入 1 个字节
        pos += 1

    name, pos = _read_name(data, pos, end, flags)
    if name:
        lvtype = lvtype.named(name)
    return lvtype, end, children


def _waveform_element(inner):
    """从波形内层簇 TD 中取出 Y 的元素类型。"""
    if isinstance(inner, _t.LVCluster):
        for field_name, ftype in inner.fields:
            if field_name == "Y" and isinstance(ftype, _t.LVArray):
                return ftype.element
    return _t.DBL


def build_record_table(lvtype):
    """后序遍历类型树，返回 `(记录表字节, 根记录下标)`。"""
    records = []

    def visit(node):
        indices = []
        if node.type_code == _t.TYPE_ARRAY:
            indices.append(visit(node.element))
        elif node.type_code == _t.TYPE_CLUSTER:
            for field_name, ftype in node.fields:
                indices.append(visit(field_type(field_name, ftype)))
        index = len(records)
        records.append(build_record(node, indices))
        return index

    root = visit(lvtype)
    return b"".join(records), root, len(records)


def parse_record_table(data, offset, count):
    """解析记录表，返回 `(记录列表, 根类型, 下一个偏移)`。

    记录列表中的容器字段在解析时只带占位类型，随后由 `_link_records` 按索引接上。
    """
    records = []
    pos = offset
    for _ in range(count):
        lvtype, pos, children = parse_td(data, pos, record=True)
        records.append((lvtype, children))
    linked = _link_records(records)
    return linked, pos


def _link_records(records):
    """把记录表中的子索引替换为实际类型。"""
    resolved = [None] * len(records)

    def resolve(index):
        if resolved[index] is not None:
            return resolved[index]
        lvtype, children = records[index]
        if lvtype.type_code == _t.TYPE_ARRAY and children:
            lvtype = _t.LVArray(resolve(children[0]), lvtype.ndims, lvtype.name)
        elif lvtype.type_code == _t.TYPE_CLUSTER and children:
            fields = []
            for slot, child in enumerate(children):
                child_type = resolve(child)
                fields.append((child_type.name or "", child_type))
            lvtype = _t.LVCluster(fields, lvtype.name)
        resolved[index] = lvtype
        return lvtype

    for i in range(len(records)):
        resolve(i)
    return resolved


def td_words(lvtype, record=False):
    """把 TD 编码为 LabVIEW `type string` 的 I16 字序列。"""
    raw = build_td(lvtype, record=record)
    return [struct.unpack_from(">h", raw, i)[0] for i in range(0, len(raw), 2)]


def words_to_bytes(words):
    """把 `type string` 的 I16 字序列还原为字节串。"""
    out = bytearray()
    for word in words:
        value = word & 0xFFFF
        out.append((value >> 8) & 0xFF)
        out.append(value & 0xFF)
    return bytes(out)


__all__ = [
    "FLAG_HAS_NAME", "pstring", "build_td", "build_record", "parse_td",
    "build_record_table", "parse_record_table", "td_words", "words_to_bytes",
]

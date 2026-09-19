"""类型描述符（TD）的编解码。

TD 有独立形式（`Variant To Flattened String` 的 `type string`、数组/簇内联子 TD）与
blob 记录形式（`Flatten To String` 的记录表）两种序列化，差别有两条：

- 数值族（类型码 `0x01..0x1F`）在 blob 记录中于 `type_specific` 之后多 1 个 `00` 字节；
- 容器在 blob 记录中用 `u16` 子记录索引代替内联子 TD。

解析侧的每一次读取都经 `bounds` 校验，越界或计数过大一律抛 `ArgumentFormatError`。
"""

import struct

from ..errors import ArgumentFormatError
from . import bounds as _bounds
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
        ("error", _t.LVCluster([("status", _t.Boolean), ("code", _t.I32), ("source", _t.String)],
                               "error")),
        ("attributes", _t.Variant),
    ]
    return _t.LVCluster(fields)


def pstring(text):
    """编码 pstring：`u8` 长度 + UTF-8 字节。"""
    raw = text.encode("utf-8")
    if len(raw) > 0xFF:
        raise ArgumentFormatError("文本过长：%d 字节（上限 255）" % len(raw))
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


def _read_pstring(data, offset, limit):
    """读取 pstring，返回 `(文本, 下一个偏移)`。"""
    _bounds.check_available(data, offset, 1, "pstring 长度")
    length = data[offset]
    _bounds.check_available(data, offset + 1, length, "pstring 内容")
    if offset + 1 + length > limit:
        _bounds.fail("pstring 越过所在记录的结尾")
    text = data[offset + 1:offset + 1 + length].decode("utf-8", "surrogateescape")
    return text, offset + 1 + length


def _read_name(data, offset, end, flags):
    """按记录/ TD 的结束位置判定名字块，返回 `(name, next_offset)`。"""
    if not (flags & FLAG_HAS_NAME):
        return None, offset
    for skip in (0, 1):
        start = offset + skip
        if start >= end or start >= len(data):
            continue
        length = data[start]
        stop = start + 1 + length
        if stop == end or stop == end - 1:
            return data[start + 1:stop].decode("utf-8", "surrogateescape"), stop
    return None, offset


def parse_td(data, offset=0, record=False, depth=0):
    """解析一个 TD。

    Parameters
    ----------
    data : bytes
        包含 TD 的字节串。
    offset : int
        TD 起始偏移。
    record : bool
        True 时按 blob 记录形式解析（含子记录索引），False 时解析内联子 TD。
    depth : int
        当前嵌套深度，用于限制递归。

    Returns
    -------
    (LVType, int, list)
        类型、下一个偏移、子记录索引列表。

    Raises
    ------
    ArgumentFormatError
        字段越界、长度或计数非法、类型码不支持。
    """
    _bounds.check_depth(depth)
    _bounds.check_available(data, offset, 4, "TD 头")
    size = _bounds.unpack(">H", data, offset, "TD 长度")[0]
    if size < 4:
        _bounds.fail("TD 长度 %d 小于头部长度" % size)
    _bounds.check_available(data, offset, size, "TD")
    flags = data[offset + 2]
    code = data[offset + 3]
    end = offset + size
    pos = offset + 4
    children = []

    if code in _t.STRING_LIKE_TYPE_CODES:
        _bounds.check_available(data, pos, 4, "文本类型的尺寸字段")
        pos += 4
        lvtype = _t.LVString(code)
    elif code in _t.ENUM_TYPE_CODES:
        count = _bounds.unpack(">H", data, pos, "枚举项数")[0]
        pos += 2
        _bounds.check_count(count, 1, end - pos, "枚举项数")
        items = []
        for _ in range(count):
            item, pos = _read_pstring(data, pos, end)
            items.append(item)
        lvtype = _t.LVEnum(code, items)
    elif code == _t.TYPE_ARRAY:
        ndims = _bounds.unpack(">H", data, pos, "数组维数")[0]
        pos += 2
        _bounds.check_count(ndims, 4, end - pos, "数组维数")
        for _ in range(ndims):
            _bounds.check_available(data, pos, 4, "数组维度尺寸")
            pos += 4
        element = _t.DBL
        if record:
            index = _bounds.unpack(">H", data, pos, "元素记录索引")[0]
            pos += 2
            children.append(index)
        else:
            element, pos, _ = parse_td(data, pos, record=False, depth=depth + 1)
        lvtype = _t.LVArray(element, ndims)
    elif code == _t.TYPE_CLUSTER:
        count = _bounds.unpack(">H", data, pos, "簇字段数")[0]
        pos += 2
        fields = []
        if record:
            _bounds.check_count(count, 2, end - pos, "簇字段数")
            for _ in range(count):
                index = _bounds.unpack(">H", data, pos, "字段记录索引")[0]
                pos += 2
                children.append(index)
                fields.append(("", _t.DBL))
        else:
            _bounds.check_count(count, 4, end - pos, "簇字段数")
            for _ in range(count):
                ftype, pos, _ = parse_td(data, pos, record=False, depth=depth + 1)
                fields.append((ftype.name or "", ftype))
        lvtype = _t.LVCluster(fields)
    elif code == _t.TYPE_WAVEFORM:
        sub_type = _bounds.unpack(">H", data, pos, "0x54 子类型")[0]
        pos += 2
        if sub_type not in (_t.SUBTYPE_WAVEFORM, _t.SUBTYPE_TIMESTAMP):
            _bounds.fail("0x54 的子类型 0x%04X 不在支持范围" % sub_type)
        if record:
            lvtype = (_t.LVTimestamp() if sub_type == _t.SUBTYPE_TIMESTAMP
                      else _t.LVWaveform(_t.DBL))
        else:
            inner, pos, _ = parse_td(data, pos, record=False, depth=depth + 1)
            lvtype = (_t.LVTimestamp() if sub_type == _t.SUBTYPE_TIMESTAMP
                      else _t.LVWaveform(_waveform_element(inner)))
    elif code == _t.TYPE_VARIANT:
        lvtype = _t.LVVariant()
    elif code in _t.FIXED_DATA_SIZE:
        lvtype = _t.numeric_of(code)
    else:
        raise ArgumentFormatError("不支持的 LabVIEW 类型码 0x%02X（偏移 %d）" % (code, offset))

    if record and _t.is_numeric_family(code):
        # blob 记录在 type_specific 之后插入 1 个字节
        pos += 1

    if pos > end:
        _bounds.fail("TD 的类型描述段越过记录结尾")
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
    """后序遍历类型树，返回 `(记录表字节, 根记录下标, 记录条数)`。"""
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
    """解析记录表，返回 `(记录列表, 下一个偏移)`。

    记录表按后序排列，因此每条记录引用的子记录下标必须小于自身下标；不满足即视为构造数据。

    Raises
    ------
    ArgumentFormatError
        记录数过大、记录越界、子记录下标不满足后序约束，或链接出的类型嵌套过深。
    """
    _bounds.check_count(count, 4, len(data) - offset, "TD 记录数")
    records = []
    pos = offset
    for index in range(count):
        lvtype, pos, children = parse_td(data, pos, record=True)
        for child in children:
            if child >= index:
                _bounds.fail("记录 %d 引用了未在它之前出现的子记录 %d" % (index, child))
        records.append((lvtype, children))
    return _link_records(records), pos


def _link_records(records):
    """把记录表中的子索引替换为实际类型。"""
    resolved = [None] * len(records)
    depths = [0] * len(records)

    def resolve(index):
        if resolved[index] is not None:
            return resolved[index]
        lvtype, children = records[index]
        depth = 0
        if lvtype.type_code == _t.TYPE_ARRAY and children:
            child_type = resolve(children[0])
            depth = depths[children[0]] + 1
            lvtype = _t.LVArray(child_type, lvtype.ndims, lvtype.name)
        elif lvtype.type_code == _t.TYPE_CLUSTER and children:
            fields = []
            for child in children:
                fields.append((resolve(child).name or "", resolve(child)))
                depth = max(depth, depths[child] + 1)
            lvtype = _t.LVCluster(fields, lvtype.name)
        if depth > _bounds.MAX_NESTING:
            _bounds.fail("记录表链接出的类型嵌套 %d 层，超过上限 %d"
                         % (depth, _bounds.MAX_NESTING))
        depths[index] = depth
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
    "field_type",
]

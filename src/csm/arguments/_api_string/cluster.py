"""Cluster 的 API String 文本编解码。

两种模式：

- Tag:Value 模式：`:` 分隔标签与值，`;` 分隔多组，`{` `}` 为可省略的边界符号；
  嵌套簇用 `ParentTag.ChildTag` 表示，子标签唯一时可省略父标签；顺序无关，只写需要改动的元素。
- 非 Tag 模式：值以 `;` 分隔并按位置对应元素；元素不足时保留原型值，多余的值被忽略。

解码结果按 `cluster_type.py_type` 构造；未设置时按字段名构造 NamedTuple。
"""

from .. import datatypes
from ..errors import ArgumentFormatError
from ..lv_variant import lvtype as _lv


def _convert():
    """延迟导入分派模块，避免与 `convert` 形成循环导入。"""
    from . import convert
    return convert


def _is_cluster(lvtype):
    """判断类型节点是否为簇。"""
    return getattr(lvtype, "type_code", None) == _lv.TYPE_CLUSTER


def _split_top(string, separators):
    """按分隔符拆分文本，忽略 `[]` 与 `{}` 内层的分隔符。"""
    parts = []
    buffer = []
    depth = 0
    for char in string:
        if char in "[{":
            depth += 1
        elif char in "]}":
            depth = max(0, depth - 1)
        if char in separators and depth == 0:
            parts.append("".join(buffer))
            buffer = []
            continue
        buffer.append(char)
    parts.append("".join(buffer))
    return parts


def _split_first_top(string, separator):
    """在顶层第一次出现分隔符处拆分；不存在时返回 None。"""
    depth = 0
    for index, char in enumerate(string):
        if char in "[{":
            depth += 1
        elif char in "]}":
            depth = max(0, depth - 1)
        elif char == separator and depth == 0:
            return string[:index], string[index + 1:]
    return None


def _strip_braces(body):
    """去掉首尾成对的花括号。"""
    if len(body) >= 2 and body[0] == "{" and body[-1] == "}":
        return body[1:-1].strip()
    return body


def _default_value(lvtype):
    """返回类型对应的默认值。"""
    code = lvtype.type_code
    if code == _lv.TYPE_BOOLEAN:
        return False
    if code == _lv.TYPE_CLUSTER:
        return _materialize(lvtype, _current_values(lvtype, None), None)
    if code == _lv.TYPE_ARRAY:
        return []
    if code == _lv.TYPE_VARIANT:
        return datatypes.EMPTY_VARIANT_BLOB
    if code == _lv.TYPE_WAVEFORM:
        if lvtype.sub_type == _lv.SUBTYPE_TIMESTAMP:
            return datatypes.LVTimestamp()
        return datatypes.LVWaveform()
    if code in (_lv.TYPE_STRING, _lv.TYPE_PATH, _lv.TYPE_PICTURE):
        return ""
    if code in (_lv.TYPE_SGL, _lv.TYPE_DBL, _lv.TYPE_EXT):
        return 0.0
    if code in (_lv.TYPE_CSG, _lv.TYPE_CDB, _lv.TYPE_CXT):
        return 0j
    if code in _lv.FIXED_DATA_SIZE:
        return 0
    return None


def _result_type(cluster_type, prototype):
    """确定解码结果的类型：显式声明的 NamedTuple，否则按字段名构造。"""
    if cluster_type.py_type is not None:
        return cluster_type.py_type
    if hasattr(prototype, "_fields") and len(prototype._fields) == len(cluster_type.fields):
        return type(prototype)
    return _lv.namedtuple_type(cluster_type.field_names())


def _coerce_value(lvtype, data):
    """把字段值整理为该字段类型的可用值。"""
    if data is None:
        return _default_value(lvtype)
    if _is_cluster(lvtype) and not hasattr(data, "_fields"):
        return _materialize(lvtype, _current_values(lvtype, data), data)
    return data


def _materialize(cluster_type, values, prototype):
    """按当前字段值构造簇值。"""
    result_type = _result_type(cluster_type, prototype)
    fields = []
    for index, (name, ftype) in enumerate(cluster_type.fields):
        current = values[index] if index < len(values) else None
        fields.append(_coerce_value(ftype, current))
    return result_type(*fields)


def _current_values(cluster_type, prototype):
    """取簇各字段的当前值；原型缺失的字段取类型默认值。"""
    values = []
    for index, (name, ftype) in enumerate(cluster_type.fields):
        raw = _lv.cluster_field(prototype, index, name) if prototype is not None else None
        values.append(_default_value(ftype) if raw is None else raw)
    return values


def _find_field(fields, name):
    """按名字查找字段下标：先精确匹配，再不区分大小写匹配。"""
    for index, (field_name, _ftype) in enumerate(fields):
        if field_name == name:
            return index
    for index, (field_name, _ftype) in enumerate(fields):
        if field_name.lower() == name.lower():
            return index
    return None


def _walk(cluster_type, segments):
    """按标签段逐层解析字段下标路径；无法解析时返回 None。"""
    index = _find_field(cluster_type.fields, segments[0])
    if index is None:
        return None
    if len(segments) == 1:
        return [index]
    sub_type = cluster_type.fields[index][1]
    if not _is_cluster(sub_type):
        return None
    rest = _walk(sub_type, segments[1:])
    if rest is None:
        return None
    return [index] + rest


def _collect_paths(cluster_type, path, names, out):
    """收集簇内所有字段的路径与小写名字序列。"""
    for index, (name, ftype) in enumerate(cluster_type.fields):
        child_path = path + [index]
        child_names = names + [name.lower()]
        out.append((child_path, child_names))
        if _is_cluster(ftype):
            _collect_paths(ftype, child_path, child_names, out)


def _resolve_path(cluster_type, tag):
    """把标签解析为字段下标路径；无法唯一确定时返回 None。"""
    segments = [segment.strip() for segment in tag.split(".") if segment.strip()]
    if not segments:
        return None
    path = _walk(cluster_type, segments)
    if path is not None:
        return path
    candidates = []
    _collect_paths(cluster_type, [], [], candidates)
    lowered = [segment.lower() for segment in segments]
    matched = [item for item in candidates if item[1][-len(lowered):] == lowered]
    if len(matched) == 1:
        return matched[0][0]
    return None


def _tag_mode(cluster_type, body):
    """判断文本是否为 Tag:Value 模式。"""
    split = _split_first_top(body, ":")
    if split is None:
        return False
    return _resolve_path(cluster_type, split[0].strip()) is not None


def _tag_pairs(body):
    """拆出 `(标签, 值文本)` 列表。"""
    pairs = []
    for part in _split_top(body, ";"):
        if not part.strip():
            continue
        split = _split_first_top(part, ":")
        if split is None:
            raise ArgumentFormatError("Tag:Value 模式下的片段缺少冒号：%r" % (part,))
        pairs.append((split[0].strip(), split[1].strip()))
    return pairs


def _assign(cluster_type, values, path, string):
    """按路径把文本解码写入对应字段。"""
    index = path[0]
    name, ftype = cluster_type.fields[index]
    if len(path) == 1:
        values[index] = _convert().api_string_to_data(string, ftype, values[index])
        return
    sub_values = _current_values(ftype, values[index])
    _assign(ftype, sub_values, path[1:], string)
    values[index] = _materialize(ftype, sub_values, values[index])


def data_to_api_string(data, cluster_type):
    """把簇编码为 Tag:Value 模式的 API String。

    Parameters
    ----------
    data : cluster data
        待编码的簇值，可为 NamedTuple、序列或映射。
    cluster_type : LVCluster
        簇类型，提供字段名与字段类型。

    Returns
    -------
    str
        形如 `{tag:data;sub.tag:data}` 的文本；嵌套簇用点号展开为完整路径。

    Raises
    ------
    ArgumentFormatError
        字段无法按其类型编码。
    """
    parts = []
    _collect(cluster_type, data, "", parts)
    return "{" + ";".join(parts) + "}"


def _collect(cluster_type, data, prefix, parts):
    """递归收集叶子字段的 `标签:值` 片段。"""
    for index, (name, ftype) in enumerate(cluster_type.fields):
        child = _lv.cluster_field(data, index, name) if data is not None else None
        if child is None:
            child = _default_value(ftype)
        if _is_cluster(ftype):
            _collect(ftype, child, prefix + name + ".", parts)
            continue
        parts.append("%s%s:%s" % (prefix, name, _convert().data_to_api_string(child, ftype)))


def api_string_to_data(string, cluster_type, prototype=None):
    """把 API String 文本解码为簇值。

    Parameters
    ----------
    string : str
        待解码的文本；空串返回 `prototype`，未给出的元素取原型值。
    cluster_type : LVCluster
        簇类型，提供字段名与字段类型。
    prototype : cluster data, optional
        原型簇值；为 None 时未给出的元素取字段类型的默认值。

    Returns
    -------
    NamedTuple
        `cluster_type.py_type` 的实例；未设置时按字段名构造 NamedTuple。

    Raises
    ------
    ArgumentFormatError
        标签不属于该簇，或元素无法按其类型解码。
    """
    body = "" if string is None else str(string).strip()
    if not body:
        if prototype is not None:
            return prototype
        return _materialize(cluster_type, _current_values(cluster_type, None), None)
    body = _strip_braces(body)

    values = _current_values(cluster_type, prototype)
    if _tag_mode(cluster_type, body):
        for tag, value_text in _tag_pairs(body):
            path = _resolve_path(cluster_type, tag)
            if path is None:
                raise ArgumentFormatError("簇中不存在标签 %r 对应的元素" % (tag,))
            _assign(cluster_type, values, path, value_text)
    else:
        for index, part in enumerate(_split_top(body, ";")):
            if index >= len(cluster_type.fields):
                break
            _name, ftype = cluster_type.fields[index]
            values[index] = _convert().api_string_to_data(part, ftype, values[index])
    return _materialize(cluster_type, values, prototype)


__all__ = ["data_to_api_string", "api_string_to_data"]

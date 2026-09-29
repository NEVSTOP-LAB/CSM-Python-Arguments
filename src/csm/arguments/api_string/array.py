"""Array 的 API String 文本编解码。

逗号分隔元素、分号分隔行，方括号 `[` `]` 为可省略的边界符号；二维及更高维数组按行嵌套。
输入为空串时取原型值，空元素被忽略。
"""

from ..errors import ArgumentFormatError
from ..lv_variant import lvtype as _lv


def _convert():
    """延迟导入分派模块，避免与 `convert` 形成循环导入。"""
    from . import convert
    return convert


def _is_array_type(element_type):
    """判断类型节点是否为数组。"""
    return getattr(element_type, "type_code", None) == _lv.TYPE_ARRAY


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


def _strip_brackets(body):
    """去掉首尾成对的方括号。"""
    if len(body) >= 2 and body[0] == "[" and body[-1] == "]":
        return body[1:-1].strip()
    return body


def _nested_shape(value):
    """取嵌套列表的形状：标量返回 `[]`，非矩形返回 None。"""
    if not isinstance(value, list):
        return []
    if not value:
        return [0]
    inner = _nested_shape(value[0])
    if inner is None:
        return None
    for item in value[1:]:
        if _nested_shape(item) != inner:
            return None
    return [len(value)] + inner


def _check_decoded_shape(value, ndims):
    """校验解码出的数组是矩形且层数等于声明维数。

    Raises
    ------
    ArgumentFormatError
        解码结果非矩形，或其嵌套层数与声明的维数不符。
    """
    shape = _nested_shape(value)
    if shape is None:
        raise ArgumentFormatError("数组文本不是矩形，无法表示 %d 维数组" % ndims)
    if len(shape) != ndims:
        raise ArgumentFormatError("数组文本的嵌套层数为 %d，与声明的 %d 维不符"
                                  % (len(shape), ndims))


def _prototype_at(prototype, index):
    """取原型数组中第 index 个元素；原型不可用时返回 None。"""
    if isinstance(prototype, (list, tuple)) and index < len(prototype):
        return prototype[index]
    return None


def _element_of(element_type):
    """数组元素类型为数组时取内层元素类型。"""
    if _is_array_type(element_type):
        return element_type.element
    return element_type


def _row_type(element_type):
    """取数组一行的类型：维数大于 1 时降一维，否则为该数组的元素类型。"""
    if not _is_array_type(element_type):
        return element_type
    if element_type.ndims > 1:
        return _lv.LVArray(element_type.element, element_type.ndims - 1)
    return element_type.element


def _is_row(data):
    """判断值是否为一行：序列且不是 NamedTuple（簇值）。"""
    return isinstance(data, (list, tuple)) and not hasattr(data, "_fields")


def _declared_ndims(element_type):
    """由传入的类型推回数组的维数。"""
    if _is_array_type(element_type):
        return element_type.ndims + 1
    return 1


#: API String 支持的数组维数上限；LabVIEW 的编解码都对更高维报错（实测）
MAX_DIMS = 2


def _check_dims(element_type):
    """检查数组维数在支持范围内。

    Raises
    ------
    ArgumentFormatError
        维数超过 `MAX_DIMS`。
    """
    ndims = _declared_ndims(element_type)
    if ndims > MAX_DIMS:
        raise ArgumentFormatError(
            "API String 只支持最多 %d 维数组，收到 %d 维" % (MAX_DIMS, ndims))


def data_to_api_string(data, element_type):
    """把数组编码为 API String。

    Parameters
    ----------
    data : sequence
        待编码的数组值；多维数组逐层嵌套，行之间用 `;` 分隔。
    element_type : LVType
        元素类型；多维数组传降一维后的子数组类型，由它决定是否需要分行。

    Returns
    -------
    str
        形如 `[a,b,c]` 或 `[a,b;c,d]` 的文本。

    Raises
    ------
    ArgumentFormatError
        值的嵌套层数与数组维数不符、各分支维度尺寸不一致（非矩形），
        或元素无法按其类型编码。
    """
    _check_dims(element_type)
    _lv.checked_array_shape(data, _declared_ndims(element_type))
    items = _lv.flatten_for_ndims(data, 1)
    if _is_array_type(element_type):
        inner = _row_type(element_type)
        return "[" + ";".join(_encode_row(row, inner) for row in items) + "]"
    element = _element_of(element_type)
    return "[" + ",".join(_encode_one(item, element) for item in items) + "]"


def _encode_row(row, element_type):
    """编码一行；该行仍为多维数组时递归输出嵌套行。"""
    items = list(row)
    if _is_array_type(element_type):
        inner = _row_type(element_type)
        return "[" + ";".join(_encode_row(item, inner) for item in items) + "]"
    element = _element_of(element_type)
    return ",".join(_encode_one(item, element) for item in items)


#: 值本身可以是序列的元素类型
_SEQUENCE_ELEMENT_CODES = (_lv.TYPE_CLUSTER, _lv.TYPE_ARRAY, _lv.TYPE_VARIANT, _lv.TYPE_WAVEFORM)


def _encode_one(data, element):
    """编码单个元素；元素类型不是容器时拒绝序列值。

    Raises
    ------
    ArgumentFormatError
        元素类型是标量，但值是一个序列（嵌套层数超过数组维数）。
    """
    if _is_row(data) and element.type_code not in _SEQUENCE_ELEMENT_CODES:
        raise ArgumentFormatError(
            "数组元素的类型为 0x%02X（标量），但值是一个序列" % element.type_code)
    return _convert().data_to_api_string(data, element)


def api_string_to_data(string, element_type, prototype=None):
    """把 API String 文本解码为数组。

    Parameters
    ----------
    string : str
        待解码的文本；空串返回 `prototype`。
    element_type : LVType
        元素类型；该类型为数组时按行解码，返回二维及以上数组。
    prototype : sequence, optional
        原型数组；元素缺失时取对应位置的元素，整体缺失时取空列表。

    Returns
    -------
    list
        一维数组返回元素列表，多维数组返回逐层嵌套的列表。

    Raises
    ------
    ArgumentFormatError
        一维目标出现行分隔符、解码结果非矩形或层数与声明维数不符，
        或元素无法按其类型解码。
    """
    body = "" if string is None else str(string).strip()
    if not body:
        return prototype if prototype is not None else []
    _check_dims(element_type)
    body = _strip_brackets(body)
    if not body:
        return []

    if _is_array_type(element_type):
        rows = _split_top(body, ";")
        row_type = _row_type(element_type)
        decoded = [api_string_to_data(row, row_type, _prototype_at(prototype, index))
                   for index, row in enumerate(rows)]
        _check_decoded_shape(decoded, element_type.ndims + 1)
        return decoded

    if len(_split_top(body, ";")) > 1:
        raise ArgumentFormatError("一维数组不接受行分隔符 ';'：%r" % (body,))
    parts = [part for part in _split_top(body, ",") if part.strip()]
    return [_convert().api_string_to_data(part, element_type, _prototype_at(prototype, index))
            for index, part in enumerate(parts)]


__all__ = ["data_to_api_string", "api_string_to_data"]

"""Enum 的 API String 文本编解码。

输入可以是枚举字符串本身，也可以是 `[序号][分隔符][枚举字符串]`；分隔符为
`--`、`__`、`==`，序号支持整数的全部写法。匹配不区分大小写，按枚举项顺序做正则匹配，
因此支持部分书写（`aut` 匹配 `Autumn`）。
"""

import re

from ..errors import ArgumentFormatError
from . import integer

#: 序号与枚举字符串之间的分隔符
SEPARATORS = ("--", "__", "==")


def data_to_api_string(data, items):
    """把枚举值编码为 API String。

    Parameters
    ----------
    data : int
        枚举项下标。
    items : sequence of str
        枚举项名字，顺序即下标。

    Returns
    -------
    str
        下标对应的枚举字符串。

    Raises
    ------
    ArgumentFormatError
        下标超出枚举项范围。
    """
    if isinstance(data, bool):
        position = int(data)
    elif isinstance(data, int):
        position = data
    elif isinstance(data, float) and data.is_integer():
        position = int(data)
    else:
        raise ArgumentFormatError("枚举下标需要整数，得到 %s" % type(data).__name__)
    sequence = list(items or ())
    if 0 <= position < len(sequence):
        return str(sequence[position])
    raise ArgumentFormatError("枚举下标 %d 超出 %d 项的范围" % (position, len(sequence)))


def _split_number(body):
    """拆出序号部分与枚举字符串部分；无分隔符时序号为空串。"""
    for separator in SEPARATORS:
        if separator in body:
            head, tail = body.split(separator, 1)
            return head.strip(), tail.strip()
    return "", body


def _match_name(sequence, name):
    """按枚举项顺序做不区分大小写的正则匹配，返回首个命中的下标。"""
    try:
        pattern = re.compile(name, re.IGNORECASE)
    except re.error:
        pattern = None
    lowered = name.lower()
    for index, item in enumerate(sequence):
        string = str(item)
        if pattern is not None:
            if pattern.search(string):
                return index
        elif lowered in string.lower():
            return index
    return None


def _match_number(sequence, number):
    """把序号与枚举项自带的序号前缀比较，返回命中的下标。"""
    for index, item in enumerate(sequence):
        string = str(item)
        for separator in SEPARATORS:
            if separator in string:
                head = string.split(separator, 1)[0].strip()
                try:
                    if integer.api_string_to_data(head) == number:
                        return index
                except ArgumentFormatError:
                    pass
                break
    return None


def api_string_to_data(string, items, prototype=0):
    """把 API String 文本解码为枚举下标。

    Parameters
    ----------
    string : str
        待解码的文本；空串返回 `prototype`。
    items : sequence of str
        枚举项名字，顺序即下标。
    prototype : int, optional
        空串时返回的原型值，默认 0。

    Returns
    -------
    int
        枚举项下标。

    Raises
    ------
    ArgumentFormatError
        枚举类型没有枚举项，或文本既不匹配枚举字符串也不构成合法下标。
    """
    body = "" if string is None else str(string).strip()
    if not body:
        return int(prototype)

    sequence = list(items or ())
    if not sequence:
        raise ArgumentFormatError("枚举类型没有可匹配的枚举项")

    number_text, name_text = _split_number(body)
    if name_text:
        position = _match_name(sequence, name_text)
        if position is not None:
            return position
    candidate = number_text or name_text
    if candidate:
        try:
            data = integer.api_string_to_data(candidate)
        except ArgumentFormatError:
            data = None
        if data is not None:
            position = _match_number(sequence, data)
            if position is not None:
                return position
            if 0 <= data < len(sequence):
                return data
            raise ArgumentFormatError("枚举序号 %d 超出 %d 项的范围" % (data, len(sequence)))
    raise ArgumentFormatError("枚举文本 %r 未匹配任何枚举项" % (string,))


__all__ = ["SEPARATORS", "data_to_api_string", "api_string_to_data"]

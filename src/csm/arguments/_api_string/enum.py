"""Enum 的 API String 文本编解码。

输入可以是枚举字符串本身，也可以是 `[序号][分隔符][枚举字符串]`；分隔符为
`--`、`__`、`==`，序号支持整数的全部写法。匹配不区分大小写，按枚举项顺序做正则匹配，
因此支持部分书写（`aut` 匹配 `Autumn`）。
"""

from ..lv_variant import lvtype as _lv
from .._c_native import c_api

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
    target = _lv.LVEnum(_lv.TYPE_ENUM_U16, tuple(items or ()))
    return c_api.convert_data_to_api_string_arguments(data, target)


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
    target = _lv.LVEnum(_lv.TYPE_ENUM_U16, tuple(items or ()))
    text = "" if string is None else str(string)
    return c_api.convert_api_string_arguments_to_data(text, target, prototype)


__all__ = ["SEPARATORS", "data_to_api_string", "api_string_to_data"]

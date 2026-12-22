"""Boolean 的 API String 文本编解码。

真值 / 假值字符串对不区分大小写；输入为空串时取原型值；数值前的 `Tag:` 前缀在解码时忽略。
"""

from ..lv_variant import lvtype as _lv
from .._c_native import c_api

#: 预定义的真值 / 假值字符串对，顺序即匹配顺序；编码使用第一对
BOOLEAN_PAIRS = (
    ("T", "F"),
    ("True", "False"),
    ("On", "Off"),
    ("Enable", "Disable"),
    ("Active", "Inactive"),
    ("valid", "Invalid"),
    ("1", "0"),
    ("Open", "Close"),
    ("Non-null", "null"),
)

#: 编码时输出的真值字符串（与 LabVIEW 实测一致）
TRUE_TEXT = "TRUE"
#: 编码时输出的假值字符串（与 LabVIEW 实测一致）
FALSE_TEXT = "FALSE"

def data_to_api_string(data):
    """把布尔值编码为 API String。

    Parameters
    ----------
    data : object
        待编码的值；按 `bool(data)` 取真假。

    Returns
    -------
    str
        `TRUE` 或 `FALSE`。
    """
    return c_api.convert_data_to_api_string_arguments(data, _lv.Boolean)


def api_string_to_data(string, prototype=False):
    """把 API String 文本解码为布尔值。

    Parameters
    ----------
    string : str
        待解码的文本；空串返回 `prototype`。
    prototype : bool, optional
        空串时返回的原型值，默认 False。

    Returns
    -------
    bool

    """
    text = "" if string is None else str(string)
    return c_api.convert_api_string_arguments_to_data(text, _lv.Boolean, prototype)


__all__ = ["BOOLEAN_PAIRS", "TRUE_TEXT", "FALSE_TEXT", "data_to_api_string", "api_string_to_data"]

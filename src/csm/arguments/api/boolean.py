"""Boolean 的 API String 文本编解码。

真值 / 假值字符串对不区分大小写；输入为空串时取原型值；数值前的 `Tag:` 前缀在解码时忽略。
"""

from ..errors import ArgumentFormatError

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

_TRUE_WORDS = tuple(pair[0].lower() for pair in BOOLEAN_PAIRS)
_FALSE_WORDS = tuple(pair[1].lower() for pair in BOOLEAN_PAIRS)


def _strip_tag(string):
    """去掉值前面的 `Tag:` 前缀；无冒号时返回去空白后的原串。"""
    body = "" if string is None else str(string).strip()
    if ":" in body:
        return body.rsplit(":", 1)[1].strip()
    return body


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
    return TRUE_TEXT if bool(data) else FALSE_TEXT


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

    Raises
    ------
    ArgumentFormatError
        文本不属于 `BOOLEAN_PAIRS` 中任何真假字符串。
    """
    body = _strip_tag(string)
    if not body:
        return bool(prototype)
    key = body.lower()
    if key in _TRUE_WORDS:
        return True
    if key in _FALSE_WORDS:
        return False
    raise ArgumentFormatError("无法识别的布尔字符串 %r" % (string,))


__all__ = ["BOOLEAN_PAIRS", "TRUE_TEXT", "FALSE_TEXT", "data_to_api_string", "api_string_to_data"]

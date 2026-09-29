"""整数（I8..I64、U8..U64）的 API String 文本编解码。

支持十进制、`0d` / `0x` / `0b` / `0o` 前缀、`D` / `H` / `O` / `B` 后缀与 `k` / `M` 数量级后缀；
输入为空串时取原型值；值前面的 `Tag:` 前缀在解码时忽略。
"""

import re

from ..errors import ArgumentFormatError

#: 数量级后缀到倍数的映射
MAGNITUDE_FACTORS = {"k": 1000, "K": 1000, "m": 1000000, "M": 1000000}

#: 进制后缀（不区分大小写）到进制的映射
BASE_SUFFIXES = {"d": 10, "h": 16, "o": 8, "b": 2}

#: 进制前缀（不区分大小写）到进制的映射
BASE_PREFIXES = {"0d": 10, "0x": 16, "0o": 8, "0b": 2}

_DIGIT_PATTERNS = {
    2: re.compile(r"^[01]+$"),
    8: re.compile(r"^[0-7]+$"),
    10: re.compile(r"^[0-9]+$"),
    16: re.compile(r"^[0-9a-fA-F]+$"),
}


def _strip_tag(string):
    """去掉值前面的 `Tag:` 前缀；无冒号时返回去空白后的原串。"""
    body = "" if string is None else str(string).strip()
    if ":" in body:
        return body.rsplit(":", 1)[1].strip()
    return body


def data_to_api_string(data):
    """把整数编码为 API String。

    Parameters
    ----------
    data : object
        待编码的值，按 `int(data)` 取整数。

    Returns
    -------
    str
        十进制文本。
    """
    return str(int(data))


def api_string_to_data(string, prototype=0):
    """把 API String 文本解码为整数。

    Parameters
    ----------
    string : str
        待解码的文本；空串返回 `prototype`。
    prototype : int, optional
        空串时返回的原型值，默认 0。

    Returns
    -------
    int

    Raises
    ------
    ArgumentFormatError
        文本不是合法的整数写法，或数字部分与声明的进制不符。
    """
    body = _strip_tag(string)
    if not body:
        return int(prototype)

    sign = 1
    if body[0] in "+-":
        sign = -1 if body[0] == "-" else 1
        body = body[1:].strip()
        if not body:
            raise ArgumentFormatError("整数文本缺少数字部分：%r" % (string,))

    base = 10
    factor = 1
    lowered = body.lower()
    if lowered[:2] in BASE_PREFIXES:
        base = BASE_PREFIXES[lowered[:2]]
        digits = body[2:]
    elif body[-1].lower() in BASE_SUFFIXES:
        base = BASE_SUFFIXES[body[-1].lower()]
        digits = body[:-1]
    elif body[-1] in MAGNITUDE_FACTORS:
        factor = MAGNITUDE_FACTORS[body[-1]]
        digits = body[:-1]
    else:
        digits = body

    digits = digits.strip()
    if not digits:
        raise ArgumentFormatError("整数文本缺少数字部分：%r" % (string,))
    if not _DIGIT_PATTERNS[base].match(digits):
        raise ArgumentFormatError("整数文本 %r 不是合法的 %d 进制数字" % (string, base))
    return sign * factor * int(digits, base)


__all__ = [
    "MAGNITUDE_FACTORS", "BASE_SUFFIXES", "BASE_PREFIXES", "data_to_api_string", "api_string_to_data",
]

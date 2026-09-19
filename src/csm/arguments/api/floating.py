"""浮点（SGL / DBL / EXT）的 API String 文本编解码。

支持普通小数、科学计数法、工程数量级后缀与特殊值；输入为空串时取原型值；
值前面的 `Tag:` 前缀在解码时忽略。
"""

import math
import re
import struct

from ..errors import ArgumentFormatError

#: 工程数量级后缀到 10 的幂的映射
MAGNITUDE_EXPONENTS = {
    "Y": 24, "Z": 21, "E": 18, "P": 15, "T": 12, "G": 9, "M": 6, "k": 3,
    "m": -3, "u": -6, "n": -9, "p": -12, "f": -15, "a": -18, "z": -21, "y": -24,
}

#: 特殊值（不区分大小写）到浮点数的映射；特殊值不允许携带单位
SPECIAL_VALUES = {
    "e": math.e,
    "-e": -math.e,
    "pi": math.pi,
    "-pi": -math.pi,
    "inf": math.inf,
    "+inf": math.inf,
    "-inf": -math.inf,
    "nan": math.nan,
}

#: 工程数量级（3 的倍数的十进制指数）到后缀；`0` 无后缀
ENGINEERING_SUFFIXES = {
    -24: "y", -21: "z", -18: "a", -15: "f", -12: "p", -9: "n", -6: "u", -3: "m",
    0: "", 3: "k", 6: "M", 9: "G", 12: "T", 15: "P", 18: "E", 21: "Z", 24: "Y",
}

#: 小数部分的正则
_NUMBER_PATTERN = re.compile(r"^[+-]?(?:[0-9]+(?:\.[0-9]*)?|\.[0-9]+)")
#: 科学计数法指数的正则
_EXPONENT_PATTERN = re.compile(r"^[eE][+-]?[0-9]+")


def _strip_tag(string):
    """去掉值前面的 `Tag:` 前缀；无冒号时返回去空白后的原串。"""
    body = "" if string is None else str(string).strip()
    if ":" in body:
        return body.rsplit(":", 1)[1].strip()
    return body


def narrow_to_single(value):
    """把值收窄为单精度可表示的取值；超出单精度范围时取 ±inf。"""
    number = float(value)
    try:
        return struct.unpack(">f", struct.pack(">f", number))[0]
    except OverflowError:
        return math.inf if number > 0 else -math.inf


def _scientific(number):
    """超出 SI 后缀范围时改用科学计数法。

    取 `repr` 的最短往返表示：DBL 需要 17 位有效数字才能唯一还原，Python 的 `repr`
    给出的就是能唯一还原的最短串，因此这里不再按 `precision` 截断。
    """
    text = repr(float(number))
    if "e" not in text and "E" not in text:
        text = "%.17E" % number
    return text.replace("e", "E")


def _trim_trailing_zeros(string):
    """去掉小数部分末尾的 0 以及多余的小数点。"""
    if "." not in string:
        return string
    trimmed = string.rstrip("0").rstrip(".")
    return trimmed or "0"


def as_real(data):
    """把值规整为浮点数；不合法时抛 `ArgumentFormatError`。"""
    if isinstance(data, bool) or not isinstance(data, (int, float)):
        raise ArgumentFormatError("浮点类型需要实数，得到 %s" % type(data).__name__)
    return float(data)


def data_to_api_string(data, precision=6):
    """把浮点数编码为 API String。

    采用工程计数法：尾数落在 `[1, 1000)`，按 3 的倍数选择 SI 后缀；
    尾数保留 `precision` 位小数并去掉末尾的 0。

    Parameters
    ----------
    data : object
        待编码的值，按 `float(data)` 取浮点数。
    precision : int, optional
        尾数的小数位数，默认 6。

    Returns
    -------
    str
        工程计数法文本，尾数按 `precision` 保留小数；数量级超出 SI 后缀范围时改用
        科学计数法（最短往返表示，不按 `precision` 截断）；`NaN`、`inf`、`-inf`
        为特殊值文本。

    Raises
    ------
    ArgumentFormatError
        `precision` 为负数。
    """
    digits = int(precision)
    if digits < 0:
        raise ArgumentFormatError("浮点精度不能为负数：%r" % (precision,))
    number = as_real(data)
    if math.isnan(number):
        return "NaN"
    if math.isinf(number):
        return "inf" if number > 0 else "-inf"
    if number == 0.0:
        return "0"

    exponent = int(math.floor(math.log10(abs(number)) / 3.0)) * 3
    if exponent < min(ENGINEERING_SUFFIXES) or exponent > max(ENGINEERING_SUFFIXES):
        return _scientific(number)
    mantissa = number / (10.0 ** exponent)
    string = _trim_trailing_zeros("%.*f" % (digits, mantissa))
    return string + ENGINEERING_SUFFIXES[exponent]


def parse(string):
    """把 API String 文本解析为 `(浮点数, 单位)`。

    Parameters
    ----------
    string : str
        待解析的文本；`Tag:` 前缀被忽略。

    Returns
    -------
    (float, str)
        数值与单位字符串；无单位时单位为空串。

    Raises
    ------
    ArgumentFormatError
        文本不是合法的浮点写法，或特殊值携带了单位。
    """
    body = _strip_tag(string)
    if not body:
        raise ArgumentFormatError("浮点文本为空")

    special = SPECIAL_VALUES.get(body.lower())
    if special is not None:
        return special, ""

    matched = _NUMBER_PATTERN.match(body)
    if not matched:
        raise ArgumentFormatError("无法识别的浮点字符串 %r" % (string,))
    number_text = matched.group(0)
    rest = body[matched.end():]

    exponent = _EXPONENT_PATTERN.match(rest)
    if exponent:
        number_text += exponent.group(0)
        return float(number_text), rest[exponent.end():].strip()

    if rest[:1].isspace():
        return float(number_text), rest.strip()
    if rest[:1] in MAGNITUDE_EXPONENTS:
        scale = MAGNITUDE_EXPONENTS[rest[0]]
        return float("%se%d" % (number_text, scale)), rest[1:].strip()
    return float(number_text), rest.strip()


def api_string_to_data(string, prototype=0.0):
    """把 API String 文本解码为浮点数。

    Parameters
    ----------
    string : str
        待解码的文本；空串返回 `prototype`。
    prototype : float, optional
        空串时返回的原型值，默认 0.0。

    Returns
    -------
    float
        单位不参与返回值，仅用于判定数量级。

    Raises
    ------
    ArgumentFormatError
        文本不是合法的浮点写法。
    """
    body = _strip_tag(string)
    if not body:
        return float(prototype)
    return parse(body)[0]


__all__ = ["MAGNITUDE_EXPONENTS", "SPECIAL_VALUES", "as_real", "narrow_to_single",
           "data_to_api_string", "api_string_to_data", "parse"]

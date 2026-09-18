"""复数（CSG / CDB / CXT）的 API String 文本编解码。

形式为 `a+bi` 或 `a-bi`，实部与虚部都采用浮点语法；输入为空串时取原型值；
值前面的 `Tag:` 前缀在解码时忽略。
"""

import math

from ..errors import ArgumentFormatError
from . import floating


def _strip_tag(text):
    """去掉值前面的 `Tag:` 前缀；无冒号时返回去空白后的原串。"""
    body = "" if text is None else str(text).strip()
    if ":" in body:
        return body.rsplit(":", 1)[1].strip()
    return body


def _sign_index(body):
    """返回虚部符号的下标；找不到时返回 None。"""
    for index in range(1, len(body)):
        char = body[index]
        if char in "+-" and body[index - 1] not in "eE":
            return index
    return None


def encode(value):
    """把复数编码为 API String。

    Parameters
    ----------
    value : object
        待编码的值，按 `complex(value)` 取复数。

    Returns
    -------
    str
        `a+bi` 或 `a-bi` 形式，实部与虚部各按浮点默认精度输出。
    """
    number = complex(value)
    sign = "-" if math.copysign(1.0, number.imag) < 0 else "+"
    return "%s%s%si" % (floating.encode(number.real), sign, floating.encode(abs(number.imag)))


def decode(text, prototype=0j):
    """把 API String 文本解码为复数。

    Parameters
    ----------
    text : str
        待解码的文本；空串返回 `prototype`。
    prototype : complex, optional
        空串时返回的原型值，默认 0j。

    Returns
    -------
    complex

    Raises
    ------
    ArgumentFormatError
        文本不是合法的 `a+bi` / `a-bi` 写法，或某一部不是合法的浮点写法。
    """
    body = _strip_tag(text)
    if not body:
        return complex(prototype)

    index = _sign_index(body)
    if index is None:
        if body[-1] in "iI":
            imag = body[:-1].strip()
            return complex(0.0, floating.parse(imag)[0] if imag else 1.0)
        raise ArgumentFormatError("复数文本缺少虚部符号：%r" % (text,))

    if body[-1] not in "iI":
        raise ArgumentFormatError("复数文本必须以 i 结尾：%r" % (text,))
    real_text = body[:index].strip()
    imag_text = body[index:-1].strip()
    real = floating.parse(real_text)[0] if real_text else 0.0
    imag = floating.parse(imag_text)[0] if imag_text else 1.0
    return complex(real, imag)


__all__ = ["encode", "decode"]

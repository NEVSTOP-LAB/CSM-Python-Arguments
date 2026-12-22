"""整数（I8..I64、U8..U64）的 API String 文本编解码。

支持十进制、`0d` / `0x` / `0b` / `0o` 前缀、`D` / `H` / `O` / `B` 后缀与 `k` / `M` 数量级后缀；
输入为空串时取原型值；值前面的 `Tag:` 前缀在解码时忽略。
"""

from ..lv_variant import lvtype as _lv
from .._c_native import c_api

#: 数量级后缀到倍数的映射
MAGNITUDE_FACTORS = {"k": 1000, "K": 1000, "m": 1000000, "M": 1000000}

#: 进制后缀（不区分大小写）到进制的映射
BASE_SUFFIXES = {"d": 10, "h": 16, "o": 8, "b": 2}

#: 进制前缀（不区分大小写）到进制的映射
BASE_PREFIXES = {"0d": 10, "0x": 16, "0o": 8, "0b": 2}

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
    return c_api.convert_data_to_api_string_arguments(int(data))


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
    text = "" if string is None else str(string)
    return c_api.convert_api_string_arguments_to_data(text, _lv.I64, prototype)


__all__ = [
    "MAGNITUDE_FACTORS", "BASE_SUFFIXES", "BASE_PREFIXES", "data_to_api_string", "api_string_to_data",
]

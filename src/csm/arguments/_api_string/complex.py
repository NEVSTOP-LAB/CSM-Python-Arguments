"""复数（CSG / CDB / CXT）的 API String 文本编解码。

编码输出 `a +bi` 或 `a -bi`（虚部符号前有一个空格，与 LabVIEW 输出一致）；解码同时接受
无空格的 `a+bi` / `a-bi`。实部与虚部都采用浮点语法；输入为空串时取原型值；值前面的
`Tag:` 前缀在解码时忽略。
"""

from ..errors import ArgumentFormatError
from . import floating
from ..lv_variant import lvtype as _lv
from .._c_native import c_api


def as_complex(data):
    """把值规整为复数；不合法时抛 `ArgumentFormatError`。"""
    try:
        return complex(data)
    except (TypeError, ValueError):
        raise ArgumentFormatError("复数类型需要复数，得到 %s" % type(data).__name__)


def narrow_to_single(value):
    """把复数收窄为实部与虚部都可被单精度表示的取值。"""
    number = complex(value)
    return complex(floating.narrow_to_single(number.real),
                   floating.narrow_to_single(number.imag))


def data_to_api_string(data):
    """把复数编码为 API String。

    Parameters
    ----------
    data : object
        待编码的值，按 `complex(data)` 取复数。

    Returns
    -------
    str
        `a +bi` 或 `a -bi` 形式，实部与虚部各按浮点默认精度输出。
    """
    return c_api.convert_data_to_api_string_arguments(as_complex(data), _lv.CDB)


def api_string_to_data(string, prototype=0j):
    """把 API String 文本解码为复数。

    Parameters
    ----------
    string : str
        待解码的文本；空串返回 `prototype`。
    prototype : complex, optional
        空串时返回的原型值，默认 0j。

    Returns
    -------
    complex

    Raises
    ------
    ArgumentFormatError
        文本不是合法的 `a +bi` / `a -bi`（或无空格写法）复数字符串，或某一部不是合法的浮点写法。
    """
    text = "" if string is None else str(string)
    return c_api.convert_api_string_arguments_to_data(text, _lv.CDB, prototype)


__all__ = ["as_complex", "narrow_to_single", "data_to_api_string", "api_string_to_data"]

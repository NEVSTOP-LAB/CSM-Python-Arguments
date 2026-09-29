"""CSM 十六进制 variant 参数（HEXSTR）编解码。

把 LabVIEW 任意数据先转为变体、再把变体的内存映像序列化为十六进制字符串，得到
`<HEXSTR>十六进制字符串` 形式的参数。二进制格式见 `csm.arguments.lv_variant`。

函数与 LabVIEW VI 的对应关系：

=========================  ====================================
本模块                      LabVIEW
=========================  ====================================
`convert_data_to_hexstr`   `CSM - Convert Data to HexStr.vi`
`convert_hexstr_to_data`   `CSM - Convert HexStr to Data.vi`
=========================  ====================================
"""

from .errors import ArgumentFormatError
from .protocol import HEXSTR, _split_argument_type, _with_argument_type
from .lv_variant import blob


def convert_data_to_hexstr(variant, lvtype=None, attributes=None):
    """把 LabVIEW 数据转换为 CSM HEXSTR 参数。

    对应 `CSM - Convert Data to HexStr.vi`。

    Parameters
    ----------
    variant : object
        待编码的数据，对应 VI 的 `Variant` 端子。Python 侧同时接受数据本身与其 LabVIEW 类型，
        因此这里传的是数据值。
    lvtype : LVType, optional
        LabVIEW 类型；省略时按 `variant` 的值推导。该形参是 Python 侧的补充：
        VI 的 `Variant` 端子自带类型，Python 值不自带。
    attributes : sequence of (str, bytes), optional
        variant 属性列表。

    Returns
    -------
    str
        `<HEXSTR>` 前缀加大写十六进制字符串，对应 VI 的 `HEX String (0-9,A-F)` 端子。
    """
    return _with_argument_type(HEXSTR, blob.build_blob(variant, lvtype, attributes).hex().upper())


def convert_hexstr_to_data(hex_string, with_type=False):
    """把 CSM HEXSTR 参数转换为 LabVIEW 数据。

    对应 `CSM - Convert HexStr to Data.vi`。

    Parameters
    ----------
    hex_string : str
        CSM HEXSTR 参数，对应 VI 的 `HEX String` 端子；类型标记可省略。
        该形参不含 VI 的 `error in (no error)` 端子，失败时由异常报告。
    with_type : bool, optional
        为 True 时同时返回解析出的 LabVIEW 类型与属性。VI 的 `Variant` 端子自带类型，
        Python 值不自带，需要时用该形参取回。

    Returns
    -------
    object or (object, LVType, list)
        解码后的值；`with_type` 为 True 时返回 `(值, 类型, 属性列表)`。

    Raises
    ------
    ArgumentFormatError
        十六进制串非法或不是合法的 variant blob。
    """
    text = "" if hex_string is None else str(hex_string).strip()
    marker, body = _split_argument_type(text)
    if marker and marker.upper() != HEXSTR.upper():
        raise ArgumentFormatError("参数的类型标记为 <%s>，不是 <%s>" % (marker, HEXSTR))
    body = body.strip()
    if not body:
        raise ArgumentFormatError("HEXSTR 参数内容为空")
    try:
        raw = bytes.fromhex(body)
    except ValueError as exc:
        raise ArgumentFormatError("HEXSTR 参数不是合法的十六进制字符串: %s" % exc)
    try:
        value, lvtype, attributes = blob.decode_blob(raw)
    except ValueError as exc:
        raise ArgumentFormatError("不是合法的 LabVIEW variant 数据: %s" % exc)
    if with_type:
        return value, lvtype, attributes
    return value


__all__ = ["convert_data_to_hexstr", "convert_hexstr_to_data"]

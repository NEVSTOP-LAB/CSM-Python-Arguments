"""CSM 十六进制 variant 参数（HEXSTR）编解码。

把 LabVIEW 任意数据先转为变体、再把变体的内存映像序列化为十六进制字符串，得到
`<HEXSTR>十六进制字符串` 形式的参数。二进制格式见 `csm.arguments.variant`。
"""

from . import protocol
from .variant import blob


def encode(value, lvtype=None, attributes=None):
    """把值编码为 CSM HEXSTR 参数。

    Parameters
    ----------
    value : object
        待编码的值。
    lvtype : LVType, optional
        LabVIEW 类型；省略时按 `value` 推导。
    attributes : sequence of (str, bytes), optional
        variant 属性列表。

    Returns
    -------
    str
        `<HEXSTR>` 前缀加大写十六进制字符串。
    """
    return protocol.with_argument_type(protocol.HEXSTR,
                                       blob.build_blob(value, lvtype, attributes).hex().upper())


def decode(argument, with_type=False):
    """把 CSM HEXSTR 参数解码为 Python 值。

    Parameters
    ----------
    argument : str
        CSM HEXSTR 参数；类型标记可省略。
    with_type : bool, optional
        为 True 时同时返回解析出的 LabVIEW 类型与属性。

    Returns
    -------
    object or (object, LVType, list)
        解码后的值；`with_type` 为 True 时返回 `(值, 类型, 属性列表)`。

    Raises
    ------
    ArgumentFormatError
        十六进制串非法或不是合法的 variant blob。
    """
    from .errors import ArgumentFormatError

    text = "" if argument is None else str(argument).strip()
    _marker, body = protocol.split_argument_type(text)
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


def encode_blob(raw):
    """把已有的 variant blob 字节编码为 CSM HEXSTR 参数。"""
    return protocol.with_argument_type(protocol.HEXSTR, bytes(raw).hex().upper())


def decode_blob(argument):
    """把 CSM HEXSTR 参数解码为 variant blob 字节。"""
    text = "" if argument is None else str(argument).strip()
    _marker, body = protocol.split_argument_type(text)
    from .errors import ArgumentFormatError
    try:
        return bytes.fromhex(body.strip())
    except ValueError as exc:
        raise ArgumentFormatError("HEXSTR 参数不是合法的十六进制字符串: %s" % exc)


__all__ = ["encode", "decode", "encode_blob", "decode_blob"]

"""API String 的分派编解码。

按 `lvtype.type_code` 把值分派到各类型模块：布尔、整数、浮点、复数、安全字符串、
时间戳、枚举、数组、簇、波形；其余类型（含变体）按 HEXSTR 方案处理。
"""

import typing

from ..errors import ArgumentFormatError
from ..protocol import HEXSTR, split_argument_type, with_argument_type
from ..variant import lvtype as _lv
from . import array, boolean, cluster, enum, floating, integer, string, timestamp, waveform
from . import complex as complex_codec

#: 整数族类型码
INTEGER_CODES = (_lv.TYPE_I8, _lv.TYPE_I16, _lv.TYPE_I32, _lv.TYPE_I64,
                 _lv.TYPE_U8, _lv.TYPE_U16, _lv.TYPE_U32, _lv.TYPE_U64)
#: 浮点族类型码
FLOAT_CODES = (_lv.TYPE_SGL, _lv.TYPE_DBL, _lv.TYPE_EXT)
#: 复数族类型码
COMPLEX_CODES = (_lv.TYPE_CSG, _lv.TYPE_CDB, _lv.TYPE_CXT)
#: 安全字符串类型码
STRING_CODES = (_lv.TYPE_STRING, _lv.TYPE_PATH, _lv.TYPE_PICTURE, _lv.TYPE_REFNUM)


def _base_code(lvtype):
    """带物理单位的数值类型映射到其基础类型码。"""
    code = lvtype.type_code
    return _lv.PHYSICAL_UNIT_BASE.get(code, code)


def encode_value(value, lvtype):
    """按 LabVIEW 类型把值编码为 API String。

    Parameters
    ----------
    value : object
        待编码的值。
    lvtype : LVType
        值的 LabVIEW 类型。

    Returns
    -------
    str
        API String 文本；变体与未单独支持的类型返回 `<HEXSTR>` 文本。

    Raises
    ------
    ArgumentFormatError
        空变体类型没有可编码的内容，或变体值不是字节串。
    """
    code = _base_code(lvtype)
    if code == _lv.TYPE_BOOLEAN:
        return boolean.encode(value)
    if code in INTEGER_CODES:
        return integer.encode(value)
    if code in FLOAT_CODES:
        return floating.encode(value)
    if code in COMPLEX_CODES:
        return complex_codec.encode(value)
    if code in STRING_CODES:
        return string.encode(value)
    if code in _lv.ENUM_TYPE_CODES:
        return enum.encode(value, getattr(lvtype, "items", ()))
    if code == _lv.TYPE_ARRAY:
        target = lvtype.element
        if lvtype.ndims > 1:
            target = _lv.LVArray(lvtype.element, lvtype.ndims - 1)
        return array.encode(value, target)
    if code == _lv.TYPE_CLUSTER:
        return cluster.encode(value, lvtype)
    if code == _lv.TYPE_WAVEFORM:
        if lvtype.sub_type == _lv.SUBTYPE_TIMESTAMP:
            return timestamp.encode(value)
        if lvtype.sub_type == _lv.SUBTYPE_WAVEFORM:
            return waveform.encode(value, lvtype)
        raise ArgumentFormatError("类型码 0x54 的子类型 %r 没有 API String 形式" % (lvtype.sub_type,))
    if code == _lv.TYPE_NULL:
        raise ArgumentFormatError("空变体类型没有 API String 形式")
    return _encode_hexstr(value)


def decode_value(text, lvtype, prototype=None):
    """按 LabVIEW 类型把 API String 解码为值。

    Parameters
    ----------
    text : str
        待解码的文本。
    lvtype : LVType
        目标 LabVIEW 类型。
    prototype : object, optional
        原型值；空串或未给出的元素按各类型的规则取该值。

    Returns
    -------
    object
        解码结果；簇与波形为 NamedTuple，时间戳为带 UTC 时区的 `datetime`。

    Raises
    ------
    ArgumentFormatError
        文本不符合该类型的语法。
    """
    code = _base_code(lvtype)
    if code == _lv.TYPE_BOOLEAN:
        return boolean.decode(text, False if prototype is None else prototype)
    if code in INTEGER_CODES:
        return integer.decode(text, 0 if prototype is None else prototype)
    if code in FLOAT_CODES:
        return floating.decode(text, 0.0 if prototype is None else prototype)
    if code in COMPLEX_CODES:
        return complex_codec.decode(text, 0j if prototype is None else prototype)
    if code in STRING_CODES:
        return string.decode(text)
    if code in _lv.ENUM_TYPE_CODES:
        return enum.decode(text, getattr(lvtype, "items", ()),
                           0 if prototype is None else prototype)
    if code == _lv.TYPE_ARRAY:
        element = lvtype.element
        if lvtype.ndims > 1:
            element = _lv.LVArray(lvtype.element, lvtype.ndims - 1)
        return array.decode(text, element, prototype)
    if code == _lv.TYPE_CLUSTER:
        return cluster.decode(text, lvtype, prototype)
    if code == _lv.TYPE_WAVEFORM:
        if lvtype.sub_type == _lv.SUBTYPE_TIMESTAMP:
            return timestamp.decode(text, prototype)
        if lvtype.sub_type == _lv.SUBTYPE_WAVEFORM:
            return waveform.decode(text, lvtype, prototype)
        raise ArgumentFormatError("类型码 0x54 的子类型 %r 没有 API String 形式" % (lvtype.sub_type,))
    if code == _lv.TYPE_NULL:
        raise ArgumentFormatError("空变体类型没有 API String 形式")
    return _decode_hexstr(text, prototype)


def _encode_hexstr(value):
    """按 HEXSTR 方案编码字节串。"""
    if value is None:
        value = b""
    if not isinstance(value, (bytes, bytearray)):
        raise ArgumentFormatError("HEXSTR 的值必须是字节串，收到 %s" % type(value).__name__)
    return with_argument_type(HEXSTR, bytes(value).hex().upper())


def _decode_hexstr(text, prototype):
    """按 HEXSTR 方案解码字节串。"""
    body = "" if text is None else str(text).strip()
    if not body:
        return prototype if prototype is not None else b""
    if body[:1] == "<":
        marker, rest = split_argument_type(body)
        if marker.upper() != HEXSTR.upper():
            raise ArgumentFormatError("HEXSTR 文本的标记为 %r" % (marker,))
        body = rest.strip()
    try:
        return bytes.fromhex("".join(body.split()))
    except ValueError as error:
        raise ArgumentFormatError("HEXSTR 内容不是合法的十六进制字符串：%s" % (error,))


def to_api_string(value, lvtype=None):
    """把值编码为 API String。

    Parameters
    ----------
    value : object
        待编码的值。
    lvtype : LVType, optional
        值的 LabVIEW 类型；省略时按 `variant.lvtype.infer` 从值推导。

    Returns
    -------
    str
        API String 文本。

    Raises
    ------
    ArgumentFormatError
        类型没有 API String 形式，或值无法按其类型编码。
    TypeError
        省略 `lvtype` 且无法从值推导类型。
    """
    if lvtype is None:
        lvtype = _lv.infer(value)
    return encode_value(value, lvtype)


def _resolve_target(target, prototype):
    """把 LVType、类型注解或原型值统一为 `(LVType, 原型值)`。"""
    if target is None:
        raise ArgumentFormatError("目标类型不能为空")
    if isinstance(target, _lv.LVType):
        return target, prototype
    resolved = _lv.resolve_annotation(target)
    if resolved is not None:
        return resolved, prototype
    if isinstance(target, type) or typing.get_origin(target) is not None:
        if prototype is not None:
            return _lv.infer(prototype), prototype
        raise ArgumentFormatError("无法识别的目标类型 %r" % (target,))
    return _lv.infer(target), (target if prototype is None else prototype)


def from_api_string(text, target, prototype=None):
    """把 API String 解码为 Python 值。

    Parameters
    ----------
    text : str
        待解码的文本。
    target : LVType or type or object
        `LVType` 实例、Python 类型注解，或用于推导类型的原型值。
    prototype : object, optional
        原型值；目标为类型时提供空串与缺失元素的取值。

    Returns
    -------
    object
        解码结果。

    Raises
    ------
    ArgumentFormatError
        目标类型无法识别，或文本不符合该类型的语法。
    TypeError
        目标为原型值且无法从中推导类型。
    """
    lvtype, proto = _resolve_target(target, prototype)
    return decode_value(text, lvtype, proto)


__all__ = [
    "INTEGER_CODES", "FLOAT_CODES", "COMPLEX_CODES", "STRING_CODES",
    "encode_value", "decode_value", "to_api_string", "from_api_string",
]

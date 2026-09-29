"""API String 的分派编解码（私有包 `_api_string` 内部）。

按 `lvtype.type_code` 把值分派到各类型模块：布尔、整数、浮点、复数、安全字符串、
时间戳、枚举、数组、簇、波形；其余类型（含变体）按 HEXSTR 方案处理。

`data_to_api_string` / `api_string_to_data` 供打包方式入口 `csm.arguments.api_string` 调用，
名字与各类型模块的同名函数一致。
"""

import operator

from ..errors import ArgumentFormatError
from ..protocol import HEXSTR, _split_argument_type, _with_argument_type
from ..lv_variant import lvtype as _lv
from . import array, boolean, cluster, enum, floating, integer, timestamp, waveform
from . import string as string_codec
from . import complex as complex_codec

#: 整数族类型码
INTEGER_CODES = (_lv.TYPE_I8, _lv.TYPE_I16, _lv.TYPE_I32, _lv.TYPE_I64,
                 _lv.TYPE_U8, _lv.TYPE_U16, _lv.TYPE_U32, _lv.TYPE_U64)
#: 浮点族类型码
FLOAT_CODES = (_lv.TYPE_SGL, _lv.TYPE_DBL)
#: 复数族类型码
COMPLEX_CODES = (_lv.TYPE_CSG, _lv.TYPE_CDB)
#: 类型表可识别但不在支持范围内的类型码：扩展精度与带物理单位的数值
UNSUPPORTED_CODES = (_lv.TYPE_EXT, _lv.TYPE_CXT,
                     0x19, 0x1A, 0x1B, 0x1C, 0x1D, 0x1E)

#: 整数类型码 -> `(最小值, 最大值)`
INTEGER_RANGES = {
    _lv.TYPE_I8: (-128, 127),
    _lv.TYPE_I16: (-32768, 32767),
    _lv.TYPE_I32: (-2147483648, 2147483647),
    _lv.TYPE_I64: (-(2 ** 63), 2 ** 63 - 1),
    _lv.TYPE_U8: (0, 255),
    _lv.TYPE_U16: (0, 65535),
    _lv.TYPE_U32: (0, 4294967295),
    _lv.TYPE_U64: (0, 2 ** 64 - 1),
}
#: 安全字符串类型码
STRING_CODES = (_lv.TYPE_STRING, _lv.TYPE_PATH, _lv.TYPE_PICTURE, _lv.TYPE_REFNUM)


def _base_code(lvtype):
    """拒绝支持范围外的类型码，返回用于分派的类型码。

    Raises
    ------
    ArgumentFormatError
        类型码属于扩展精度（`0x0B` / `0x0E`）或带物理单位的数值（`0x19..0x1E`）。
    """
    code = lvtype.type_code
    if code in UNSUPPORTED_CODES:
        raise ArgumentFormatError(
            "类型码 0x%02X 不在支持范围：CSM API String 的 Float / Complex 只定义 "
            "SGL / DBL 与 CSG / CDB；带物理单位的数值与扩展精度均未实现" % code)
    return code


def _check_integer_value(data, code):
    """编码前校验整数取值：必须是整数或整值浮点，且落在声明类型的范围内。

    Raises
    ------
    ArgumentFormatError
        值不是整数，或超出该类型码的取值范围。
    """
    if isinstance(data, float):
        if not data.is_integer():
            raise ArgumentFormatError("值 %r 不是整数，无法编码为类型码 0x%02X" % (data, code))
        value = int(data)
    else:
        try:
            value = operator.index(data)
        except TypeError:
            raise ArgumentFormatError("值 %r 不是整数，无法编码为类型码 0x%02X" % (data, code))
    low, high = INTEGER_RANGES[code]
    if value < low or value > high:
        raise ArgumentFormatError(
            "值 %d 超出类型码 0x%02X 的取值范围 [%d, %d]" % (value, code, low, high))


def data_to_api_string(data, lvtype):
    """按 LabVIEW 类型把一个值编码为 API String。

    Parameters
    ----------
    data : object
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
        return boolean.data_to_api_string(data)
    if code in INTEGER_CODES:
        _check_integer_value(data, code)
        return integer.data_to_api_string(data)
    if code in FLOAT_CODES:
        value = floating.as_real(data)
        return floating.data_to_api_string(floating.narrow_to_single(value)
                                           if code == _lv.TYPE_SGL else value)
    if code in COMPLEX_CODES:
        value = complex_codec.as_complex(data)
        return complex_codec.data_to_api_string(complex_codec.narrow_to_single(value)
                                                if code == _lv.TYPE_CSG else value)
    if code in STRING_CODES:
        return string_codec.data_to_api_string(data)
    if code in _lv.ENUM_TYPE_CODES:
        return enum.data_to_api_string(data, getattr(lvtype, "items", ()))
    if code == _lv.TYPE_ARRAY:
        target = lvtype.element
        if lvtype.ndims > 1:
            target = _lv.LVArray(lvtype.element, lvtype.ndims - 1)
        return array.data_to_api_string(data, target)
    if code == _lv.TYPE_CLUSTER:
        return cluster.data_to_api_string(data, lvtype)
    if code == _lv.TYPE_WAVEFORM:
        if lvtype.sub_type == _lv.SUBTYPE_TIMESTAMP:
            return timestamp.data_to_api_string(data)
        if lvtype.sub_type == _lv.SUBTYPE_WAVEFORM:
            return waveform.data_to_api_string(data, lvtype)
        raise ArgumentFormatError("类型码 0x54 的子类型 %r 没有 API String 形式" % (lvtype.sub_type,))
    if code == _lv.TYPE_NULL:
        raise ArgumentFormatError("空变体类型没有 API String 形式")
    return _data_to_hexstr(data)


def api_string_to_data(string, lvtype, prototype=None):
    """按 LabVIEW 类型把 API String 解码为一个值。

    Parameters
    ----------
    string : str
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
        return boolean.api_string_to_data(string, False if prototype is None else prototype)
    if code in INTEGER_CODES:
        return integer.api_string_to_data(string, 0 if prototype is None else prototype)
    if code in FLOAT_CODES:
        value = floating.api_string_to_data(string, 0.0 if prototype is None else prototype)
        return floating.narrow_to_single(value) if code == _lv.TYPE_SGL else value
    if code in COMPLEX_CODES:
        value = complex_codec.api_string_to_data(string, 0j if prototype is None else prototype)
        return complex_codec.narrow_to_single(value) if code == _lv.TYPE_CSG else value
    if code in STRING_CODES:
        return string_codec.api_string_to_data(string)
    if code in _lv.ENUM_TYPE_CODES:
        return enum.api_string_to_data(string, getattr(lvtype, "items", ()),
                                       0 if prototype is None else prototype)
    if code == _lv.TYPE_ARRAY:
        element = lvtype.element
        if lvtype.ndims > 1:
            element = _lv.LVArray(lvtype.element, lvtype.ndims - 1)
        return array.api_string_to_data(string, element, prototype)
    if code == _lv.TYPE_CLUSTER:
        return cluster.api_string_to_data(string, lvtype, prototype)
    if code == _lv.TYPE_WAVEFORM:
        if lvtype.sub_type == _lv.SUBTYPE_TIMESTAMP:
            return timestamp.api_string_to_data(string, prototype)
        if lvtype.sub_type == _lv.SUBTYPE_WAVEFORM:
            return waveform.api_string_to_data(string, lvtype, prototype)
        raise ArgumentFormatError("类型码 0x54 的子类型 %r 没有 API String 形式" % (lvtype.sub_type,))
    if code == _lv.TYPE_NULL:
        raise ArgumentFormatError("空变体类型没有 API String 形式")
    return _api_string_to_hexstr(string, prototype)


def _data_to_hexstr(data):
    """按 HEXSTR 方案编码字节串。"""
    if data is None:
        data = b""
    if not isinstance(data, (bytes, bytearray)):
        raise ArgumentFormatError("HEXSTR 的值必须是字节串，收到 %s" % type(data).__name__)
    return _with_argument_type(HEXSTR, bytes(data).hex().upper())


def _api_string_to_hexstr(string, prototype):
    """按 HEXSTR 方案解码字节串。"""
    body = "" if string is None else str(string).strip()
    if not body:
        return prototype if prototype is not None else b""
    if body[:1] == "<":
        marker, rest = _split_argument_type(body)
        if marker.upper() != HEXSTR.upper():
            raise ArgumentFormatError("HEXSTR 文本的标记为 %r" % (marker,))
        body = rest.strip()
    try:
        return bytes.fromhex("".join(body.split()))
    except ValueError as error:
        raise ArgumentFormatError("HEXSTR 内容不是合法的十六进制字符串：%s" % (error,))


__all__ = [
    "INTEGER_CODES", "FLOAT_CODES", "COMPLEX_CODES", "STRING_CODES",
    "UNSUPPORTED_CODES", "INTEGER_RANGES",
    "data_to_api_string", "api_string_to_data",
]

"""CSM API String 参数编解码（无类型标记的纯文本参数）。

打包方式入口：pack 级两个函数在本模块定义，按 LabVIEW 类型分派的实现在私有包
`_api_string/`；各类型模块由本模块转出，`api_string.boolean` 等路径照旧可用。

函数与 LabVIEW VI 的对应关系：

======================================  ==================================================
本模块                                    LabVIEW
======================================  ==================================================
`convert_data_to_api_string_arguments`  `Data To API String Arguments.vi`
`convert_api_string_arguments_to_data`  `Convert API String Arguments to Data(variant).vi`
======================================  ==================================================
"""

import typing

from .errors import ArgumentFormatError
from .lv_variant import lvtype as _lv
from ._api_string import (array, boolean, cluster, complex, convert, enum, floating, integer,
                          string, timestamp, waveform)
from ._c_native import c_api


def convert_data_to_api_string_arguments(data, lvtype=None):
    """把 LabVIEW 数据转换为 CSM API String 参数。

    对应 `Data To API String Arguments.vi`。

    Parameters
    ----------
    data : object
        待编码的数据。
    lvtype : LVType, optional
        数据的 LabVIEW 类型；省略时按 `lv_variant.lvtype.infer` 从数据推导。
        该形参对应 VI 的 `data` 端子所携带的变体类型，Python 侧以类型对象显式给出。

    Returns
    -------
    str
        API String 文本。

    Raises
    ------
    ArgumentFormatError
        类型没有 API String 形式、整数超出声明类型的取值范围，或数据无法按其类型编码。
    TypeError
        省略 `lvtype` 且无法从数据推导类型。

    Notes
    -----
    VI 的 `error in (no error)` / `error out` 在 Python 侧由异常承载；
    `reference cluster data` 不适用（簇类型本身带字段名与字段类型）；
    `No Tag Mode(F)` 尚未提供。
    """
    return c_api.convert_data_to_api_string_arguments(data, lvtype)


def _resolve_lvtype(lvtype, prototype):
    """把 LVType、类型注解或原型值统一为 `(LVType, 原型值)`。"""
    if lvtype is None:
        if prototype is None:
            raise ArgumentFormatError("目标类型不能为空")
        return _lv.infer(prototype), prototype
    if isinstance(lvtype, _lv.LVType):
        return lvtype, prototype
    resolved = _lv.resolve_annotation(lvtype)
    if resolved is not None:
        return resolved, prototype
    if isinstance(lvtype, type) or typing.get_origin(lvtype) is not None:
        if prototype is not None:
            return _lv.infer(prototype), prototype
        raise ArgumentFormatError("无法识别的目标类型 %r" % (lvtype,))
    return _lv.infer(lvtype), (lvtype if prototype is None else prototype)


def convert_api_string_arguments_to_data(string, lvtype=None, prototype=None):
    """把 CSM API String 参数转换为 LabVIEW 数据。

    对应 `Convert API String Arguments to Data(variant).vi`。

    Parameters
    ----------
    string : str
        待解码的文本。
    lvtype : LVType or type or object, optional
        目标 LabVIEW 类型；可以给 `LVType` 实例、Python 类型注解，或用于推导类型的原型值。
        该形参对应 VI 的 `Type` 端子，因与内置名 `type` 冲突而改名。
    prototype : object, optional
        原型值；空串与缺失元素取该值。省略且 `lvtype` 为原型值时，原型值即 `lvtype` 本身。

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

    Notes
    -----
    解码**不校验**结果是否落在声明类型的取值范围内：实测 `Convert API String Arguments to
    Data(variant).vi` 对 `256` 配 U8、`-1` 配 U8 都原样解析且不报错，返回值可能超出声明
    类型。需要按声明类型把关时由调用方判断，或改用 HEXSTR。

    VI 的 `error in (no error)` / `error` 在 Python 侧由异常承载；
    `Strict Label Check?(T)` 尚未提供，簇解码按标签能否解析到字段自动选择模式。
    """
    target, proto = _resolve_lvtype(lvtype, prototype)
    text = "" if string is None else str(string)
    return c_api.convert_api_string_arguments_to_data(text, target, proto)


__all__ = [
    "array", "boolean", "cluster", "complex", "convert", "enum", "floating",
    "integer", "string", "timestamp", "waveform",
    "convert_data_to_api_string_arguments", "convert_api_string_arguments_to_data",
]

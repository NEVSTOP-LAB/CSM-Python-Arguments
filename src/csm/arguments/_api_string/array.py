"""C API String array adapter."""

from ..lv_variant import lvtype as _lv
from .._c_native import c_api


def _target_type(element_type):
    if getattr(element_type, "type_code", None) == _lv.TYPE_ARRAY:
        return _lv.LVArray(element_type.element, element_type.ndims + 1)
    return _lv.LVArray(element_type)


def data_to_api_string(data, element_type):
    """把数组编码为 API String。

    Parameters
    ----------
    data : sequence
        待编码的数组值。
    element_type : LVType
        数组元素类型；若为数组类型则按其维数增加一层。

    Returns
    -------
    str
        CSM API String 数组文本。
    """
    return c_api.convert_data_to_api_string_arguments(data, _target_type(element_type))


def api_string_to_data(string, element_type, prototype=None):
    """把 API String 解码为数组。

    Parameters
    ----------
    string : str
        待解码的数组文本。
    element_type : LVType
        数组元素类型；若为数组类型则按其维数增加一层。
    prototype : sequence, optional
        解码使用的原型值。

    Returns
    -------
    list
        解码后的数组。
    """
    text = "" if string is None else str(string)
    return c_api.convert_api_string_arguments_to_data(
        text, _target_type(element_type), prototype)


__all__ = ["data_to_api_string", "api_string_to_data"]

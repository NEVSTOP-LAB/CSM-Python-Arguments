"""C API String conversion dispatch adapter."""

from .._c_native import c_api


def data_to_api_string(data, lvtype):
    """按 LabVIEW 类型把值编码为 API String。

    Parameters
    ----------
    data : object
        待编码的值。
    lvtype : LVType
        值的 LabVIEW 类型。

    Returns
    -------
    str
        API String 文本。
    """
    return c_api.convert_data_to_api_string_arguments(data, lvtype)


def api_string_to_data(string, lvtype, prototype=None):
    """按 LabVIEW 类型把 API String 解码为值。

    Parameters
    ----------
    string : str
        待解码的文本。
    lvtype : LVType
        目标 LabVIEW 类型。
    prototype : object, optional
        解码使用的原型值。

    Returns
    -------
    object
        解码后的值。
    """
    text = "" if string is None else str(string)
    return c_api.convert_api_string_arguments_to_data(text, lvtype, prototype)


__all__ = ["data_to_api_string", "api_string_to_data"]

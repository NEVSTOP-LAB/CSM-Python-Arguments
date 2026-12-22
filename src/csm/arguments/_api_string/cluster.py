"""C API String cluster adapter."""

from .._c_native import c_api


def data_to_api_string(data, cluster_type):
    """把簇编码为 API String。

    Parameters
    ----------
    data : object
        待编码的簇值。
    cluster_type : LVCluster
        簇类型，包含字段名与字段类型。

    Returns
    -------
    str
        CSM API String 簇文本。
    """
    return c_api.convert_data_to_api_string_arguments(data, cluster_type)


def api_string_to_data(string, cluster_type, prototype=None):
    """把 API String 解码为簇值。

    Parameters
    ----------
    string : str
        待解码的簇文本。
    cluster_type : LVCluster
        目标簇类型。
    prototype : object, optional
        解码使用的原型簇值。

    Returns
    -------
    NamedTuple
        解码后的簇值。
    """
    text = "" if string is None else str(string)
    return c_api.convert_api_string_arguments_to_data(text, cluster_type, prototype)


__all__ = ["data_to_api_string", "api_string_to_data"]

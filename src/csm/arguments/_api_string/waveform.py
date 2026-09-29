"""Waveform 的 API String 文本编解码。

LabVIEW 波形是簇 `{t0, dt, Y, error, attributes}`。本模块在 `lvtype` 为波形类型时构造等价簇，
复用簇编解码，并返回 `datatypes.LVWaveform`。`attributes` 是变体 blob，没有 API String 形式，
不写入文本，解码时沿用原型值。
"""

from .. import datatypes
from ..lv_variant import lvtype as _lv
from . import cluster

#: 错误簇类型 `{status, code, source}`
ERROR_TYPE = _lv.LVCluster(
    [("status", _lv.Boolean), ("code", _lv.I32), ("source", _lv.String)],
    py_type=datatypes.LVError,
)


def cluster_type_for(lvtype, with_attributes=False):
    """构造波形对应的簇类型。

    Parameters
    ----------
    lvtype : LVWaveform
        波形类型；`element` 为 Y 的元素类型。
    with_attributes : bool, optional
        是否包含 `attributes` 字段；编码时为 False，解码时为 True。

    Returns
    -------
    LVCluster
        `py_type` 为 `datatypes.LVWaveform` 的簇类型。
    """
    element = getattr(lvtype, "element", None) or _lv.DBL
    fields = [
        ("t0", _lv.TimestampType),
        ("dt", _lv.DBL),
        ("Y", _lv.LVArray(element)),
        ("error", ERROR_TYPE),
    ]
    if with_attributes:
        fields.append(("attributes", _lv.Variant))
    return _lv.LVCluster(fields, py_type=datatypes.LVWaveform)


def data_to_api_string(data, lvtype):
    """把波形编码为 API String。

    Parameters
    ----------
    data : datatypes.LVWaveform or cluster data
        待编码的波形值。
    lvtype : LVWaveform
        波形类型。

    Returns
    -------
    str
        形如 `{t0:...;dt:...;Y:[...];error.status:...}` 的文本，不含 `attributes`。

    Raises
    ------
    ArgumentFormatError
        字段无法按其类型编码。
    """
    return cluster.data_to_api_string(data, cluster_type_for(lvtype, False))


def api_string_to_data(string, lvtype, prototype=None):
    """把 API String 文本解码为波形。

    Parameters
    ----------
    string : str
        待解码的文本；空串返回 `prototype`，未给出的元素取原型值。
    lvtype : LVWaveform
        波形类型。
    prototype : datatypes.LVWaveform, optional
        原型波形值，提供 `attributes` 等未在文本中出现的元素。

    Returns
    -------
    datatypes.LVWaveform
        `t0` 为 `datatypes.LVTimestamp`；`attributes` 取自原型。

    Raises
    ------
    ArgumentFormatError
        标签不属于波形簇，或元素无法按其类型解码。
    """
    result = cluster.api_string_to_data(string, cluster_type_for(lvtype, True), prototype)
    if hasattr(result, "_replace"):
        return result._replace(t0=datatypes.timestamp_of(result.t0))
    return result


__all__ = ["ERROR_TYPE", "cluster_type_for", "data_to_api_string", "api_string_to_data"]

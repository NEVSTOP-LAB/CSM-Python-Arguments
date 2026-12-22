"""Timestamp 的 API String 文本编解码。

语法为 `TimeStamp_String(Format_String)`；省略括号与格式串时按 RFC3339 解析，
空串取当前时间，返回值一律为带 UTC 时区的 `datetime`。
"""

import datetime

from .. import datatypes
from ..errors import ArgumentFormatError
from ..lv_variant import lvtype as _lv
from .._c_native import c_api

#: LabVIEW 时间格式串的包装前缀
LABVIEW_FORMAT_PREFIX = "%<"
#: LabVIEW 时间格式串的包装后缀
LABVIEW_FORMAT_SUFFIX = ">T"

def now():
    """返回当前时刻的带 UTC 时区 `datetime`。"""
    return datetime.datetime.now(datetime.timezone.utc)


def labview_format_to_strftime(format_string):
    """把 LabVIEW 时间格式串转换为 `strftime` / `strptime` 格式串。

    Parameters
    ----------
    format_string : str
        形如 `%<%Y-%m-%d %H:%M:%S>T` 的格式串；不带包装时原样返回。

    Returns
    -------
    str
        去掉 `%<` / `>T` 包装后的格式串。
    """
    string = "" if format_string is None else str(format_string).strip()
    if string.startswith(LABVIEW_FORMAT_PREFIX) and string.endswith(LABVIEW_FORMAT_SUFFIX):
        return string[len(LABVIEW_FORMAT_PREFIX):-len(LABVIEW_FORMAT_SUFFIX)]
    return string


def _to_datetime(data):
    """把 `datetime`、`Timestamp` 或秒数统一为带 UTC 时区的 `datetime`。"""
    if isinstance(data, datetime.datetime):
        if data.tzinfo is None:
            return data.replace(tzinfo=datetime.timezone.utc)
        return data.astimezone(datetime.timezone.utc)
    if isinstance(data, datatypes.LVTimestamp):
        return data.to_datetime()
    if isinstance(data, (int, float)):
        return datatypes.timestamp_of(data).to_datetime()
    raise ArgumentFormatError("无法把 %s 转换为时间戳" % type(data).__name__)


def data_to_api_string(data, format_string=None):
    """把时间戳编码为 API String。

    Parameters
    ----------
    data : datetime.datetime or datatypes.LVTimestamp or int or float
        待编码的时刻；naive `datetime` 按 UTC 处理。
    format_string : str, optional
        LabVIEW 时间格式串，例如 `%<%Y-%m-%d %H:%M:%S>T`；省略时输出 RFC3339 文本。

    Returns
    -------
    str
        由 CSM-C-Arguments 生成的 RFC3339 文本。

    Raises
    ------
    ArgumentFormatError
        给出自定义格式串时抛出；C 公共 API 暂未公开该参数。
    """
    moment = _to_datetime(data)
    if format_string is not None:
        raise ArgumentFormatError(
            "C API 暂不公开自定义 Timestamp 输出格式；跟踪 "
            "https://github.com/NEVSTOP-LAB/CSM-C-Arguments/issues/9")
    return c_api.convert_data_to_api_string_arguments(
        datatypes.LVTimestamp.from_datetime(moment), _lv.TimestampType)


def api_string_to_data(string, prototype=None):
    """把 API String 文本解码为时间戳。

    Parameters
    ----------
    string : str
        待解码的文本；空串返回当前时间。
    prototype : object, optional
        保留的原型参数，时间戳不使用该值。

    Returns
    -------
    datetime.datetime
        带 UTC 时区的时刻。

    Raises
    ------
    ArgumentFormatError
        文本既不是 RFC3339，也不能按其中的格式串解析。
    """
    text = "" if string is None else str(string)
    return c_api.convert_api_string_arguments_to_data(text, _lv.TimestampType)


__all__ = [
    "LABVIEW_FORMAT_PREFIX", "LABVIEW_FORMAT_SUFFIX",
    "now", "labview_format_to_strftime", "data_to_api_string", "api_string_to_data",
]

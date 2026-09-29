"""Timestamp 的 API String 文本编解码。

语法为 `TimeStamp_String(Format_String)`；省略括号与格式串时按 RFC3339 解析，
空串取当前时间，返回值一律为带 UTC 时区的 `datetime`。
"""

import datetime
import re

from .. import datatypes
from ..errors import ArgumentFormatError

#: LabVIEW 时间格式串的包装前缀
LABVIEW_FORMAT_PREFIX = "%<"
#: LabVIEW 时间格式串的包装后缀
LABVIEW_FORMAT_SUFFIX = ">T"

#: RFC3339 文本的正则
_RFC3339_PATTERN = re.compile(
    r"^([0-9]{4})-([0-9]{2})-([0-9]{2})[Tt ]"
    r"([0-9]{2}):([0-9]{2}):([0-9]{2})"
    r"(?:\.([0-9]+))?"
    r"(Z|z|[+-][0-9]{2}:?[0-9]{2})?$"
)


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
        省略格式串时为 RFC3339（毫秒精度）文本；给出格式串时为
        `TimeStamp_String(Format_String)`，墙钟时间取本机时区，与
        `CSM - Timestamp to API String Arguments.vi` 的解码方向一致。
    """
    moment = _to_datetime(data)
    if format_string is None:
        return "%s.%03dZ" % (moment.strftime("%Y-%m-%dT%H:%M:%S"), moment.microsecond // 1000)
    local = moment.astimezone()
    return "%s(%s)" % (local.strftime(labview_format_to_strftime(format_string)), format_string)


def _parse_with_format(time_text, format_string):
    """按 `strftime` 格式串解析时间文本，返回带 UTC 时区的 `datetime`。

    无时区信息的文本按本机时区解释：LabVIEW 的 `Text to Timestamp` 用本地时区解析
    自定义格式的时间文本（实测 `2023-10-11 22:54:33(%<%Y-%m-%d %H:%M:%S>T)` 在 UTC+8 上
    等于 `2023-10-11T14:54:33.000Z`）。
    """
    try:
        moment = datetime.datetime.strptime(time_text, format_string)
    except ValueError as error:
        raise ArgumentFormatError("时间文本 %r 与格式串 %r 不匹配：%s"
                                 % (time_text, format_string, error))
    return moment.astimezone(datetime.timezone.utc)


def _parse_rfc3339(body):
    """解析 RFC3339 文本，返回带 UTC 时区的 `datetime`。"""
    matched = _RFC3339_PATTERN.match(body)
    if not matched:
        raise ArgumentFormatError("无法识别的时间戳文本 %r" % (body,))
    year, month, day, hour, minute, second = (int(part) for part in matched.groups()[:6])
    fraction = matched.group(7) or ""
    microsecond = int((fraction + "000000")[:6])
    zone = matched.group(8)
    try:
        moment = datetime.datetime(year, month, day, hour, minute, second, microsecond,
                                   tzinfo=datetime.timezone.utc)
    except ValueError as error:
        raise ArgumentFormatError("时间戳文本 %r 不是合法时间：%s" % (body, error))
    if zone and zone.lower() != "z":
        sign = -1 if zone[0] == "+" else 1
        digits = zone[1:].replace(":", "")
        hours, minutes = int(digits[:2]), int(digits[2:])
        if hours > 23 or minutes > 59:
            raise ArgumentFormatError(
                "时间戳文本 %r 的时区偏移超出范围：%s" % (body, zone))
        offset = datetime.timedelta(hours=hours, minutes=minutes)
        try:
            moment += sign * offset
        except (OverflowError, ValueError) as error:
            raise ArgumentFormatError(
                "时间戳文本 %r 加上时区偏移后超出可表示范围：%s" % (body, error))
    return moment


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
    body = "" if string is None else str(string).strip()
    if not body:
        return now()

    if body.endswith(")"):
        opened = body.rfind("(")
        if opened > 0:
            time_text = body[:opened].strip()
            inner = body[opened + 1:-1].strip()
            if len(inner) >= 2 and inner[0] == inner[-1] and inner[0] in "\"'":
                inner = inner[1:-1]
            return _parse_with_format(time_text, labview_format_to_strftime(inner))
    return _parse_rfc3339(body)


__all__ = [
    "LABVIEW_FORMAT_PREFIX", "LABVIEW_FORMAT_SUFFIX",
    "now", "labview_format_to_strftime", "data_to_api_string", "api_string_to_data",
]

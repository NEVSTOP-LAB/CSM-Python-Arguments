"""LabVIEW 数据类型的 Python 表示。

本模块定义在 API String 与 HEXSTR 两层编解码之间共用的值对象。簇一律以
NamedTuple 表示，字段名与 LabVIEW 簇元素名一致。
"""

import datetime
import math
import typing

from .errors import ArgumentFormatError

#: LabVIEW 时间戳纪元（1904-01-01T00:00:00Z）
EPOCH_1904 = datetime.datetime(1904, 1, 1, tzinfo=datetime.timezone.utc)

#: 一秒对应的时间戳小数单位数（2^64）
FRACTION_PER_SECOND = 1 << 64

#: 时间戳秒数的 int64 上限
SECONDS_LIMIT = 1 << 63


class LVError(typing.NamedTuple):
    """LabVIEW 错误簇 `{status: Boolean, code: I32, source: String}`。"""

    status: bool = False
    code: int = 0
    source: str = ""

    @property
    def is_error(self):
        """status 为 True 时表示错误，否则为警告或无错误。"""
        return bool(self.status)

    @classmethod
    def from_code(cls, code, source="", status=None):
        """按错误码构造；未指定 status 时以 `code != 0` 判定。"""
        if status is None:
            status = code != 0
        return cls(bool(status), int(code), source)


class LVTimestamp(typing.NamedTuple):
    """LabVIEW 时间戳。

    数据为 128 位定长：`seconds` 为 1904-01-01T00:00:00Z 起算的秒数，
    `fraction` 为秒以下部分，单位为 2^-64 秒。
    """

    seconds: int = 0
    fraction: int = 0

    def to_datetime(self):
        """转换为带时区的 `datetime`；小数部分按微秒取整。

        Raises
        ------
        ArgumentFormatError
            该时刻超出 `datetime` 可表示的范围。
        """
        micro = (self.fraction * 1000000 + FRACTION_PER_SECOND // 2) // FRACTION_PER_SECOND
        try:
            base = EPOCH_1904 + datetime.timedelta(seconds=self.seconds)
            return base + datetime.timedelta(microseconds=int(micro))
        except (OverflowError, ValueError):
            raise ArgumentFormatError("时间戳 %d 秒超出 datetime 可表示的范围" % self.seconds)

    @classmethod
    def from_datetime(cls, value):
        """由 `datetime` 构造；naive 时间按 UTC 处理。"""
        if value.tzinfo is None:
            value = value.replace(tzinfo=datetime.timezone.utc)
        moment = value.astimezone(datetime.timezone.utc)
        delta = moment - EPOCH_1904
        seconds = delta.days * 86400 + delta.seconds
        fraction = (delta.microseconds * FRACTION_PER_SECOND) // 1000000
        return cls(seconds, fraction)

    def to_seconds(self):
        """转换为以秒为单位的浮点数。"""
        return self.seconds + self.fraction / float(FRACTION_PER_SECOND)


#: 空变体 blob 的字节（20 字节）：无数据的 variant
EMPTY_VARIANT_BLOB = bytes.fromhex("26008000" "00000001" "00040000" "00010000" "00000000")


class LVWaveform(typing.NamedTuple):
    """LabVIEW 波形簇 `{t0, dt, Y, error, attributes}`。"""

    t0: typing.Any = LVTimestamp()
    dt: float = 0.0
    Y: typing.Any = ()
    error: typing.Any = LVError()
    attributes: typing.Any = EMPTY_VARIANT_BLOB


#: Waveform 的默认变量属性值
EMPTY_WAVEFORM_ATTRIBUTES = EMPTY_VARIANT_BLOB


def timestamp_of(value):
    """接受 `Timestamp`、`datetime`、`int`/`float` 秒数，统一为 `Timestamp`。"""
    if isinstance(value, LVTimestamp):
        return value
    if isinstance(value, datetime.datetime):
        return LVTimestamp.from_datetime(value)
    if isinstance(value, (int, float)):
        if isinstance(value, float) and not math.isfinite(value):
            raise ArgumentFormatError("时间戳秒数 %r 不是有限值" % (value,))
        seconds = int(value // 1)
        if not -SECONDS_LIMIT <= seconds < SECONDS_LIMIT:
            raise ArgumentFormatError("时间戳秒数 %r 超出 int64 范围" % (value,))
        fraction = int(round((value - seconds) * FRACTION_PER_SECOND))
        if fraction >= FRACTION_PER_SECOND:
            seconds += 1
            fraction -= FRACTION_PER_SECOND
        return LVTimestamp(seconds, fraction)
    raise ArgumentFormatError("无法把 %s 转换为时间戳" % type(value).__name__)


def error_of(value):
    """接受 `Error`、`dict`、序列或 `None`，统一为 `Error`。"""
    if isinstance(value, LVError):
        return value
    if value is None:
        return LVError()
    if isinstance(value, dict):
        return LVError(bool(value.get("status", False)), int(value.get("code", 0)),
                       str(value.get("source", "")))
    if isinstance(value, (list, tuple)) and len(value) >= 3:
        return LVError(bool(value[0]), int(value[1]), str(value[2]))
    raise ArgumentFormatError("无法把 %s 转换为错误簇" % type(value).__name__)


__all__ = [
    "LVError", "LVTimestamp", "LVWaveform", "EPOCH_1904", "FRACTION_PER_SECOND",
    "EMPTY_VARIANT_BLOB", "EMPTY_WAVEFORM_ATTRIBUTES", "SECONDS_LIMIT",
    "timestamp_of", "error_of",
]

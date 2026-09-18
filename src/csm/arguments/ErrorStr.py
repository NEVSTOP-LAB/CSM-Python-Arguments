"""CSM 错误参数（ERRSTR）编解码。

LabVIEW 错误簇的错误描述通常含回车换行，直接作为 CSM 参数会破坏消息解析，因此把
错误簇的 code 与 source 编码为可读字符串：

- 错误：`<ErrStr>[Error: error-code] error-description`
- 警告：`<ErrStr>[Warning: error-code] warning-description`

描述部分按 SAFESTR 规则转义，但不重复添加 `<SafeStr>` 标记。`code` 为 0 时编码为空串。

函数与 LabVIEW VI 的对应关系：

============================  =======================================
本模块                        LabVIEW
============================  =======================================
`convert_error_to_argument`   `CSM - Convert Error to Argument.vi`
`convert_argument_to_error`   `CSM - Convert Argument to Error.vi`
============================  =======================================
"""

import re

from . import datatypes
from .protocol import ERRSTR, _split_argument_type, _with_argument_type
from .SafeStr import make_string_arguments_safe, revert_arguments_safe_string

#: 错误参数前缀 `[Error|Warning: code]`
_PATTERN = re.compile(r"^\[(Error|Warning):\s*(-?\d+)\]\s*(.*)$", re.S)


def convert_error_to_argument(error):
    """把 LabVIEW 错误簇转换为 CSM 错误参数。

    对应 `CSM - Convert Error to Argument.vi`。

    Parameters
    ----------
    error : Error or dict or sequence
        错误簇，对应 VI 的 `Error` 端子；字段为 `status`、`code`、`source`。

    Returns
    -------
    str
        错误参数，对应 VI 的 `Argument` 端子：
        `<ErrStr>[Error|Warning: code] source`；`code` 为 0 时返回空串。
    """
    item = datatypes.error_of(error)
    if item.code == 0:
        return ""
    kind = "Error" if item.status else "Warning"
    body = make_string_arguments_safe(item.source, ignore_argument_type=True)
    return _with_argument_type(ERRSTR, "[%s: %d]%s" % (kind, item.code, body))


def convert_argument_to_error(argument):
    """把 CSM 错误参数转换为 LabVIEW 错误簇。

    对应 `CSM - Convert Argument to Error.vi`。

    Parameters
    ----------
    argument : str
        CSM 错误参数，对应 VI 的 `Argument` 端子。

    Returns
    -------
    Error
        错误簇，对应 VI 的 `Error` 端子；`code` 为 0 的输入（含空串）返回无错误的空错误簇。

    Raises
    ------
    ArgumentFormatError
        字符串不是合法的 CSM 错误参数。
    """
    from .errors import ArgumentFormatError

    text = "" if argument is None else str(argument)
    if not text.strip():
        return datatypes.Error(False, 0, "")
    marker, body = _split_argument_type(text)
    if marker and marker.upper() != ERRSTR.upper():
        raise ArgumentFormatError("参数的类型标记为 <%s>，不是 <%s>" % (marker, ERRSTR))
    match = _PATTERN.match(body)
    if not match:
        raise ArgumentFormatError("不是合法的 CSM 错误参数: %s" % text)
    kind, code, source = match.group(1), int(match.group(2)), match.group(3)
    return datatypes.Error(kind == "Error", code,
                           revert_arguments_safe_string(source, force_convert=True))


__all__ = ["convert_error_to_argument", "convert_argument_to_error"]

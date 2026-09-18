"""CSM 错误参数（ERRSTR）编解码。

LabVIEW 错误簇的错误描述通常含回车换行，直接作为 CSM 参数会破坏消息解析，因此把
错误簇的 code 与 source 编码为可读字符串：

- 错误：`<ErrStr>[Error: error-code] error-description`
- 警告：`<ErrStr>[Warning: error-code] warning-description`

描述部分按 SAFESTR 规则转义，但不重复添加 `<SafeStr>` 标记。`code` 为 0 时编码为空串。
"""

import re

from . import datatypes, protocol

#: 错误参数前缀
PATTERN = re.compile(r"^\[(Error|Warning):\s*(-?\d+)\]\s*(.*)$", re.S)


def encode(error):
    """把 LabVIEW 错误簇编码为 CSM 错误参数。

    Parameters
    ----------
    error : Error or dict or sequence
        错误簇；字段为 `status`、`code`、`source`。

    Returns
    -------
    str
        `<ErrStr>[Error|Warning: code] source`；`code` 为 0 时返回空串。
    """
    from . import SafeStr

    item = datatypes.error_of(error)
    if item.code == 0:
        return ""
    kind = "Error" if item.status else "Warning"
    body = SafeStr.make_safe(item.source, ignore_argument_type=True)
    return protocol.with_argument_type(protocol.ERRSTR, "[%s: %d]%s" % (kind, item.code, body))


def decode(argument):
    """把 CSM 错误参数解码为 LabVIEW 错误簇。

    Parameters
    ----------
    argument : str
        CSM 错误参数。

    Returns
    -------
    Error
        `code` 为 0 的输入（含空串）返回无错误的空错误簇。

    Raises
    ------
    ArgumentFormatError
        字符串不是合法的 CSM 错误参数。
    """
    from . import SafeStr
    from .errors import ArgumentFormatError

    text = "" if argument is None else str(argument)
    if not text.strip():
        return datatypes.Error(False, 0, "")
    marker, body = protocol.split_argument_type(text)
    if marker and marker.upper() != protocol.ERRSTR.upper():
        raise ArgumentFormatError("参数的类型标记为 <%s>，不是 <%s>" % (marker, protocol.ERRSTR))
    match = PATTERN.match(body)
    if not match:
        raise ArgumentFormatError("不是合法的 CSM 错误参数: %s" % text)
    kind, code, source = match.group(1), int(match.group(2)), match.group(3)
    return datatypes.Error(kind == "Error", code, SafeStr.revert(source, force=True))


__all__ = ["PATTERN", "encode", "decode"]

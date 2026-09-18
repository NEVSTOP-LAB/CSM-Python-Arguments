"""CSM 参数编码类型标记的提取。

参数采用 `<Argument Type> STRING FORMAT ARGUMENT` 形式：整串前缀 `<标记>` 声明编码
方案，标记之后是编码后的内容。未带标记时按 CSM API String 处理。
"""

import re

#: 匹配开头的 `<标记>` 前缀
MARKER_PATTERN = re.compile(r"^<([^<>]*)>")

#: 安全字符串标记（CSM 内置 SAFESTR 编码方案）
SAFESTR = "SafeStr"
#: 错误参数标记（CSM 内置 ERRSTR 编码方案）
ERRSTR = "ErrStr"
#: 十六进制 variant 参数标记（CSM 内置 HEXSTR 编码方案）
HEXSTR = "HEXSTR"


def split_argument_type(argument):
    """拆分参数字符串的类型标记与内容。

    Parameters
    ----------
    argument : str
        参数字符串。

    Returns
    -------
    (str, str)
        `(类型标记, 标记之后的内容)`；无标记时标记为空串、内容为原串。
    """
    text = "" if argument is None else str(argument)
    match = MARKER_PATTERN.match(text)
    if not match:
        return "", text
    return match.group(1), text[match.end():]


def argument_type(argument):
    """提取参数字符串的编码类型标记。

    Parameters
    ----------
    argument : str
        参数字符串。

    Returns
    -------
    str
        类型标记原文（区分大小写）；无标记时返回空串。
    """
    return split_argument_type(argument)[0]


def is_argument_type(argument, expected):
    """判断参数的类型标记是否为 `expected`（不区分大小写）。

    Parameters
    ----------
    argument : str
        参数字符串。
    expected : str
        期望的类型标记。

    Returns
    -------
    bool
    """
    return argument_type(argument).upper() == expected.upper()


def with_argument_type(argument_type_text, body):
    """拼接类型标记与内容。"""
    return "<%s>%s" % (argument_type_text, body)


__all__ = [
    "MARKER_PATTERN", "SAFESTR", "ERRSTR", "HEXSTR",
    "split_argument_type", "argument_type", "is_argument_type", "with_argument_type",
]

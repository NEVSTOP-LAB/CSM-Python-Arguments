"""CSM 参数编码类型标记的提取。

参数采用 `<Argument Type> STRING FORMAT ARGUMENT` 形式：整串前缀 `<标记>` 声明编码
方案，标记之后是编码后的内容。未带标记时按 CSM API String 处理。

`argument_type` 对应 `CSM - Argument Type.vi` 的 `Argument Type` 输出；该 VI 的
`Arguments (Dup)` 输出只是把输入原样传出，Python 侧不需要单独的对应函数。
"""

import re

from ._c_native import c_api

#: 匹配开头的 `<标记>` 前缀
_MARKER_PATTERN = re.compile(r"^<([^<>]*)>")

#: 安全字符串标记（CSM 内置 SAFESTR 编码方案）
SAFESTR = "SafeStr"
#: 错误参数标记（CSM 内置 ERRSTR 编码方案）
ERRSTR = "ErrStr"
#: 十六进制 variant 参数标记（CSM 内置 HEXSTR 编码方案）
HEXSTR = "HEXSTR"
#: 共享缓冲区引用参数标记（CSM MassData 插件）
MASSDATA = "MassData"


def _split_argument_type(arguments):
    """拆分参数字符串的类型标记与标记之后的内容。"""
    text = "" if arguments is None else str(arguments)
    match = _MARKER_PATTERN.match(text)
    if not match:
        return "", text
    return match.group(1), text[match.end():]


def _with_argument_type(argument_type_text, body):
    """拼接类型标记与内容。"""
    return "<%s>%s" % (argument_type_text, body)


def _is_argument_type(arguments, expected):
    """判断参数的类型标记是否为 `expected`（不区分大小写）。"""
    return argument_type(arguments).upper() == expected.upper()


def argument_type(arguments):
    """提取参数字符串的编码类型标记。

    对应 `CSM - Argument Type.vi` 的 `Argument Type` 输出。

    Parameters
    ----------
    arguments : str
        参数字符串。

    Returns
    -------
    str
        类型标记原文（区分大小写）；无标记或 `<>` 时返回空串。
    """
    text = "" if arguments is None else str(arguments)
    return c_api.argument_type(text)


__all__ = ["SAFESTR", "ERRSTR", "HEXSTR", "MASSDATA", "argument_type"]

"""CSM 安全字符串参数（SAFESTR）编解码。

参数字符串中出现 CSM 关键字时会破坏消息解析，因此把关键字替换为 `%Hex` 转义序列，
并在发生替换时用 `<SafeStr>` 标记声明这是安全字符串。

关键字表来自 `CSM - Keywords.vi` 实测：`->|`、`->`、`-@`、`-&`、`<-`、回车、换行、
制表符、`//`、`>>>>`、`>>>`、`>>`、`;`、`,`，替换时先长后短。
`%` 先于关键字替换为 `%25`，使还原过程无歧义；`%` 本身不是关键字，不会触发标记。

函数与 LabVIEW VI 的对应关系：

===============================  ==========================================
本模块                            LabVIEW
===============================  ==========================================
`make_string_arguments_safe`     `CSM - Make String Arguments Safe.vi`
`revert_arguments_safe_string`   `CSM - Revert Arguments-Safe String.vi`
===============================  ==========================================
"""

from .protocol import SAFESTR, _split_argument_type, _with_argument_type

#: CSM 关键字，长的排在前面以避免短关键字截断长关键字；对应 `CSM - Keywords.vi` 的 `Keywords`
KEYWORDS = ("->|", "->", "-@", "-&", "<-", "\r", "\n", "\t", "//", ">>>>", ">>>", ">>", ";", ",")

#: CSM 关键字 -> `%Hex` 形式；对应 `CSM - Keywords.vi` 的 `Keywords (%Hex Format)`
KEYWORDS_PERCENT = dict((word, "".join("%%%02X" % byte for byte in word.encode("utf-8")))
                        for word in KEYWORDS)


def _percent_hex(text):
    """把字符串按 UTF-8 字节逐字节转成 `%XX` 序列。"""
    return "".join("%%%02X" % byte for byte in text.encode("utf-8"))


def _is_hex(pair):
    """判断两个字符是否都是十六进制数字。"""
    for char in pair:
        if char not in "0123456789abcdefABCDEF":
            return False
    return True


def _unescape_percent(text):
    """把 `%XX` 序列还原为字节，再按 UTF-8 解码。"""
    raw = bytearray()
    index = 0
    length = len(text)
    while index < length:
        char = text[index]
        if char == "%" and index + 3 <= length:
            pair = text[index + 1:index + 3]
            if _is_hex(pair):
                raw.append(int(pair, 16))
                index += 3
                continue
        raw.extend(char.encode("utf-8", "surrogateescape"))
        index += 1
    return raw.decode("utf-8", "surrogateescape")


def make_string_arguments_safe(argument_string, ignore_argument_type=False):
    """把参数字符串转换为 CSM 安全字符串参数。

    对应 `CSM - Make String Arguments Safe.vi`。

    Parameters
    ----------
    argument_string : str
        原始字符串参数，对应 VI 的 `Argument String` 端子。
    ignore_argument_type : bool, optional
        为 True 时不添加 `<SafeStr>` 类型标记，对应 VI 的 `Ignore Argument Type(F)` 端子。

    Returns
    -------
    str
        安全字符串参数，对应 VI 的 `Safe Argument String` 端子；
        不含关键字时原样返回（`%` 仍会转义为 `%25`）。
    """
    text = "" if argument_string is None else str(argument_string)
    escaped = text.replace("%", "%25")
    escaped_keyword = False
    for word in KEYWORDS:
        if word in escaped:
            escaped = escaped.replace(word, KEYWORDS_PERCENT[word])
            escaped_keyword = True
    if escaped_keyword and not ignore_argument_type:
        return _with_argument_type(SAFESTR, escaped)
    return escaped


def revert_arguments_safe_string(safe_argument_string, force_convert=False):
    """把安全字符串参数还原为原始字符串。

    对应 `CSM - Revert Arguments-Safe String.vi`。

    Parameters
    ----------
    safe_argument_string : str
        安全的字符串参数，对应 VI 的 `Safe Argument String` 端子。
    force_convert : bool, optional
        为 True 时不检查类型标记，直接还原内容，对应 VI 的 `Force Convert (F)` 端子。

    Returns
    -------
    str
        原始字符串参数，对应 VI 的 `Origin Argument String` 端子；
        未携带 `SAFESTR` 标记且 `force_convert` 为 False 时原样返回。
    """
    text = "" if safe_argument_string is None else str(safe_argument_string)
    marker, body = _split_argument_type(text)
    if not force_convert:
        if marker.upper() != SAFESTR.upper():
            return text
    elif not marker:
        body = text
    return _unescape_percent(body)


__all__ = ["KEYWORDS", "KEYWORDS_PERCENT",
           "make_string_arguments_safe", "revert_arguments_safe_string"]

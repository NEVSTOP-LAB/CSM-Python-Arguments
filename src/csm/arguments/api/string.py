"""String / Path / Tag / Refnum 的 API String 文本编解码。

这四类共用安全字符串（SafeStr）规则：编码时转义 `%` 与 CSM 关键字，解码时还原。
CSM API String 不带 `<SafeStr>` 类型标记，因此编码时忽略标记、解码时强制还原。
"""

from ..SafeStr import KEYWORDS, make_string_arguments_safe, revert_arguments_safe_string


def data_to_api_string(data):
    """把字符串编码为 API String。

    Parameters
    ----------
    data : object
        待编码的值，按 `str(data)` 取文本；None 视作空串。

    Returns
    -------
    str
        转义后的文本；不含 `<SafeStr>` 类型标记。
    """
    return make_string_arguments_safe("" if data is None else str(data),
                                      ignore_argument_type=True)


def api_string_to_data(string):
    """把 API String 还原为原文。

    Parameters
    ----------
    string : str
        待解码的文本；None 视作空串。

    Returns
    -------
    str
        还原后的文本；类型标记存在时一并去掉。
    """
    return revert_arguments_safe_string("" if string is None else str(string),
                                        force_convert=True)


__all__ = ["KEYWORDS", "data_to_api_string", "api_string_to_data"]

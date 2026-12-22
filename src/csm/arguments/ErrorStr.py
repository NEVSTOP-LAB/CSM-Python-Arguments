"""CSM 错误参数（ERRSTR）编解码。

LabVIEW 错误簇的错误描述通常含回车换行，直接作为 CSM 参数会破坏消息解析，因此把
错误簇的 code 与 source 编码为可读字符串：

- 错误：`<ErrStr>[Error: error-code] error-description`
- 警告：`<ErrStr>[Warning: error-code] warning-description`

描述部分按 SAFESTR 规则转义，但不重复添加 `<SafeStr>` 标记。`code` 为 0 时编码为空串。

解码不报错：头部 `[Kind: code]` 缺失或不是合法写法时，整段文本作为 `source`、`code` 取 0、
`status` 取 True；`Kind` 不区分大小写，非 `Warning` 即视为错误；`code` 超出 I32 时按 I32 饱和。

函数与 LabVIEW VI 的对应关系：

============================  =======================================
本模块                        LabVIEW
============================  =======================================
`convert_error_to_argument`   `CSM - Convert Error to Argument.vi`
`convert_argument_to_error`   `CSM - Convert Argument to Error.vi`
============================  =======================================
"""

from . import datatypes
from ._c_native import c_api

def convert_error_to_argument(error):
    """把 LabVIEW 错误簇转换为 CSM 错误参数。

    对应 `CSM - Convert Error to Argument.vi`。

    Parameters
    ----------
    error : LVError or dict or sequence
        错误簇，对应 VI 的 `Error` 端子；字段为 `status`、`code`、`source`。

    Returns
    -------
    str
        错误参数，对应 VI 的 `Argument` 端子：
        `<ErrStr>[Error|Warning: code] source`；`code` 为 0 时返回空串。
    """
    item = datatypes.error_of(error)
    return c_api.convert_error_to_argument(item)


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
        错误簇，对应 VI 的 `Error` 端子。空串与只有空白的文本返回无错误的空错误簇；
        `SAFESTR` 标记的参数返回还原后的文本，不再解析头部；
        其余文本把首个 `[Kind: code]` 头部解析为 `status` 与 `code`，
        无法解析时 `status` 取 True、`code` 取 0，整段文本作为 `source`。
        `status` 为 `Kind` 不是 `Warning`（不区分大小写）；
        `source` 去掉两端空白，`SAFESTR` 标记的参数只去尾部空白。
    """
    text = "" if argument is None else str(argument)
    return c_api.convert_argument_to_error(text)


__all__ = ["convert_error_to_argument", "convert_argument_to_error"]

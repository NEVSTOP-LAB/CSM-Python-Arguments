"""CSM Python 参数编解码。

包结构::

    csm.arguments.SafeStr     安全字符串（SAFESTR）
    csm.arguments.ErrorStr    LabVIEW 错误簇参数（ERRSTR）
    csm.arguments.HexStr      variant 二进制参数（HEXSTR）
    csm.arguments.protocol    参数编码类型标记
    csm.arguments.datatypes   LabVIEW 数据类型的 Python 表示
    csm.arguments.lv_variant  variant 二进制格式编解码
    csm.arguments.api_string  CSM API String 文本编解码

编解码函数按 LabVIEW VI 命名，一一对应：

==================================================  ==================================================
本包                                                  LabVIEW
==================================================  ==================================================
`SafeStr.make_string_arguments_safe`                 `CSM - Make String Arguments Safe.vi`
`SafeStr.revert_arguments_safe_string`               `CSM - Revert Arguments-Safe String.vi`
`ErrorStr.convert_error_to_argument`                 `CSM - Convert Error to Argument.vi`
`ErrorStr.convert_argument_to_error`                 `CSM - Convert Argument to Error.vi`
`HexStr.convert_data_to_hexstr`                      `CSM - Convert Data to HexStr.vi`
`HexStr.convert_hexstr_to_data`                      `CSM - Convert HexStr to Data.vi`
`protocol.argument_type`                             `CSM - Argument Type.vi`
`api_string.convert_data_to_api_string_arguments`    `Data To API String Arguments.vi`
`api_string.convert_api_string_arguments_to_data`    `Convert API String Arguments to Data(variant).vi`
==================================================  ==================================================

示例::

    from csm.arguments import ErrorStr, HexStr, SafeStr
    from csm.arguments.datatypes import LVError

    ErrorStr.convert_error_to_argument(LVError(True, -1, "文件未找到"))
    HexStr.convert_data_to_hexstr([1, 2, 3])
    SafeStr.make_string_arguments_safe("a,b;c")
"""

from . import ErrorStr, HexStr, SafeStr, api_string, datatypes, protocol, lv_variant
from .ErrorStr import convert_argument_to_error, convert_error_to_argument
from .HexStr import convert_data_to_hexstr, convert_hexstr_to_data
from .SafeStr import make_string_arguments_safe, revert_arguments_safe_string
from .errors import ArgumentFormatError

__all__ = [
    "datatypes", "protocol", "lv_variant", "api_string",
    "SafeStr", "ErrorStr", "HexStr",
    "ArgumentFormatError",
    "make_string_arguments_safe", "revert_arguments_safe_string",
    "convert_error_to_argument", "convert_argument_to_error",
    "convert_data_to_hexstr", "convert_hexstr_to_data",
]

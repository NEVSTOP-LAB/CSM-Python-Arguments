"""CSM MassData 引用参数（MassData）编解码。

把 LabVIEW 扁平化后的数据字节写入环形缓冲区，返回只含位置与长度的引用参数：

- 不带数据类型：`<MassData>Start:<N>;Size:<N>`
- 带数据类型：`<MassData>Start:<N>;Size:<N>;DataType:<T>`

`Start` 为缓冲区位置，范围 `[0, 缓存容量)`；`Size` 为字节数，不超过缓存容量；
`DataType` 是可选的数据类型标签，共享核心不解释其内容。一维数组的扁平化格式以
4 字节大端 U32 元素数（array Size）开头，后接大端元素。

本模块按当前平台与 Python 位数通过 ctypes 加载随包分发的共享核心库 `csm_massdata`
（Windows x86/x64、Linux x64/arm64），使 LabVIEW、C、C# 与 Python 访问同一份共享区域；
没有对应二进制或共享核心加载失败时使用同语义的进程内环形缓冲区（加载失败发出
`RuntimeWarning`）。进程内缓冲区默认 50 MB，最大 1 GiB，旧参数读取当前位置的数据，
不检测覆盖。

环境变量 `CSM_MASSDATA_BACKEND` 选择后端：`auto`（默认，加载失败回退并告警）、
`native`（必须使用共享核心，失败抛 `ArgumentFormatError`）、`local`（直接使用进程内
环形缓冲区）。

函数与 LabVIEW VI 的对应关系：

==============================================  ==================================================
本模块                                          LabVIEW
==============================================  ==================================================
`convert_massdata_to_argument`                  `CSM - Convert MassData to Argument.vim`
`convert_massdata_to_argument_with_datatype`    `CSM - Convert MassData to Argument With DataType.vim`
`convert_argument_to_massdata`                  `CSM - Convert Argument to MassData.vim`
`massdata_data_type_string`                     `CSM - MassData Data Type String.vi`
`config_massdata_parameter_cache_size`          `CSM - Config MassData Parameter Cache Size.vi`
`massdata_parameter_status`                     `CSM - MassData Parameter Status.vi`
==============================================  ==================================================
"""

import typing

from ._massdata import reference
from .errors import ArgumentFormatError
from ._c_native import c_api

#: 默认缓存容量（字节）
DEFAULT_CACHE_SIZE = reference.DEFAULT_CACHE_SIZE

#: 参数字符串缓冲区上限（字节，含结尾 NUL）
MAX_ARGUMENT_LEN = reference.MAX_ARGUMENT_LEN

#: 数据类型标签的兼容参考长度；共享核心不据此截断或拒绝
MAX_DATATYPE_LEN = reference.MAX_DATATYPE_LEN

#: 缓存容量上限（字节）
MAX_CACHE_SIZE = reference.MAX_CACHE_SIZE


class MassDataOperation(typing.NamedTuple):
    """最近一次 MassData 读写操作的状态。"""

    start: int = 0
    size: int = 0
    total: int = 0


def _as_bytes(data):
    """把数据输入规范为字节串。"""
    if data is None:
        return b""
    if isinstance(data, bytes):
        return data
    if isinstance(data, bytearray):
        return bytes(data)
    if isinstance(data, memoryview):
        try:
            return data.tobytes()
        except (TypeError, ValueError, BufferError, MemoryError) as exc:
            raise ArgumentFormatError("无法读取 MassData 数据: %s" % exc)
    raise ArgumentFormatError("MassData 数据必须是 bytes、bytearray 或 memoryview")


def _check_data_type(data_type):
    """校验数据类型标签为可编码的 UTF-8 字符串。"""
    if not isinstance(data_type, str):
        raise ArgumentFormatError("MassData 的 DataType 必须是字符串")
    if "\x00" in data_type:
        raise ArgumentFormatError("MassData 的 DataType 不能包含 NUL 字符")
    try:
        data_type.encode("utf-8")
    except UnicodeEncodeError as exc:
        raise ArgumentFormatError("MassData 的 DataType 无法编码为 UTF-8: %s" % exc)
    return data_type


def convert_massdata_to_argument(data):
    """把 LabVIEW 扁平化后的数据字节写入 MassData 缓冲区并返回不带 DataType 的引用参数。

    对应 `CSM - Convert MassData to Argument.vim`。

    Parameters
    ----------
    data : bytes or bytearray or memoryview or None
        待保存的扁平化字节，对应 VI 的 `Data` 端子（一维数组以 4 字节大端 U32 元素数
        开头，后接大端元素）；`None` 视作零长度数据。

    Returns
    -------
    str
        `<MassData>Start:<N>;Size:<N>` 形式的参数。

    Raises
    ------
    ArgumentFormatError
        数据不是字节类对象、长度超过缓存容量，或生成的参数超出长度上限。
    """
    payload = _as_bytes(data)
    return c_api.convert_massdata_to_argument(payload)


def convert_massdata_to_argument_with_datatype(data, data_type):
    """把 LabVIEW 扁平化后的数据字节写入 MassData 缓冲区并返回带 DataType 的引用参数。

    对应 `CSM - Convert MassData to Argument With DataType.vim`。

    Parameters
    ----------
    data : bytes or bytearray or memoryview or None
        待保存的扁平化字节，对应 VI 的 `Data` 端子（一维数组以 4 字节大端 U32 元素数
        开头，后接大端元素）；`None` 视作零长度数据。
    data_type : str
        数据类型标签，例如 `"1D I32"`；原样写入 `DataType:` 字段。

    Returns
    -------
    str
        `<MassData>Start:<N>;Size:<N>;DataType:<T>` 形式的参数。

    Raises
    ------
    ArgumentFormatError
        数据类型不是字符串或含 NUL、数据不是字节类对象、数据长度超过缓存容量，
        或生成的参数超出长度上限。
    """
    payload = _as_bytes(data)
    return c_api.convert_massdata_to_argument(payload, _check_data_type(data_type))


def convert_argument_to_massdata(argument):
    """把 MassData 引用参数还原为 LabVIEW 扁平化后的数据字节。

    对应 `CSM - Convert Argument to MassData.vim`。

    Parameters
    ----------
    argument : str
        MassData 引用参数，对应 VI 的 `MassData Argument` 端子；空串返回空字节。

    Returns
    -------
    bytes
        引用位置处的扁平化字节（一维数组以 4 字节大端 U32 元素数开头，后接大端元素）。
        参数指向的数据被覆盖后读取当前位置的内容，不检测覆盖。

    Raises
    ------
    ArgumentFormatError
        参数不是合法的 MassData 引用，或 `Start` / `Size` 超出当前缓存范围。
    """
    text = "" if argument is None else str(argument)
    if text == "":
        return b""
    return c_api.convert_argument_to_massdata(text)


def massdata_data_type_string(argument):
    """提取 MassData 参数中的 DataType 字段。

    对应 `CSM - MassData Data Type String.vi`；VI 的 `Argument (Dup)` 输出只是把输入
    原样传出，Python 侧不单独返回。

    Parameters
    ----------
    argument : str
        MassData 参数字符串，对应 VI 的 `MassData Argument` 端子。

    Returns
    -------
    str
        第一个 `DataType:` 之后、下一个分号之前的文本；没有该字段时返回空串。
        该函数只做文本查找，不校验参数是否完整合法。
    """
    text = "" if argument is None else str(argument)
    return c_api.massdata_data_type_string(text)


def config_massdata_parameter_cache_size(size, reset=False):
    """配置 MassData 后台缓存容量。

    对应 `CSM - Config MassData Parameter Cache Size.vi`。

    Parameters
    ----------
    size : int
        新的缓存容量（字节），范围 `1 .. 1073741824`。
    reset : bool, optional
        为 True 时重建数据区并把读写游标与状态归零；为 False 且容量与当前值相同时
        不切换数据区。容量不同时重建数据区并从旧写游标之后继续。

    Raises
    ------
    ArgumentFormatError
        容量或 `reset` 不合法，或共享核心配置失败。
    """
    if not isinstance(size, int) or isinstance(size, bool):
        raise ArgumentFormatError("MassData 缓存容量必须是整数")
    if size <= 0 or size > MAX_CACHE_SIZE:
        raise ArgumentFormatError(
            "MassData 缓存容量 %d 超出范围 [1, %d]" % (size, MAX_CACHE_SIZE))
    if not isinstance(reset, bool):
        raise ArgumentFormatError("MassData 的 reset 必须是布尔值")
    c_api.config_massdata_parameter_cache_size(size, reset)


def massdata_parameter_status():
    """读取 MassData 后端的最近读写操作与当前缓存容量。

    对应 `CSM - MassData Parameter Status.vi`。

    Returns
    -------
    tuple
        `(active_read, active_write, cache_size)`，前两项为 `MassDataOperation`
        （`start`、`size`、`total`），`cache_size` 为当前容量（字节）。
    """
    active_read, active_write, cache_size = c_api.massdata_parameter_status()
    return (
        MassDataOperation(*active_read),
        MassDataOperation(*active_write),
        cache_size,
    )


__all__ = [
    "DEFAULT_CACHE_SIZE", "MAX_ARGUMENT_LEN", "MAX_DATATYPE_LEN", "MAX_CACHE_SIZE",
    "MassDataOperation",
    "convert_massdata_to_argument",
    "convert_massdata_to_argument_with_datatype",
    "convert_argument_to_massdata",
    "massdata_data_type_string",
    "config_massdata_parameter_cache_size",
    "massdata_parameter_status",
]

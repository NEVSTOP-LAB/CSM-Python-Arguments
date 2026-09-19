"""CSM API String 文本编解码。

按 LabVIEW 类型分模块：

    boolean    布尔
    integer    整数（I8..I64、U8..U64）
    floating   浮点（SGL / DBL）
    complex    复数（CSG / CDB）
    string     String / Path / Tag / Refnum 的安全字符串
    timestamp  时间戳
    enum       枚举
    array      数组
    cluster    簇
    waveform   波形
    convert    按 LabVIEW 类型分派

每个类型模块提供方向相反的两个函数，对应两个多态 VI 在该类型下的实例：

- `data_to_api_string` — `Convert Data To API String Arguments.vim`
- `api_string_to_data` — `Convert API String Arguments to Data.vim`

包级入口按 VI 命名：

- `convert_data_to_api_string_arguments` — `Data To API String Arguments.vi`
- `convert_api_string_arguments_to_data` — `Convert API String Arguments to Data(variant).vi`
"""

from . import (array, boolean, cluster, complex, convert, enum, floating, integer,
               string, timestamp, waveform)
from .convert import convert_api_string_arguments_to_data, convert_data_to_api_string_arguments

__all__ = [
    "array", "boolean", "cluster", "complex", "convert", "enum", "floating",
    "integer", "string", "timestamp", "waveform",
    "convert_data_to_api_string_arguments", "convert_api_string_arguments_to_data",
]

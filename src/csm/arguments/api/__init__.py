"""CSM API String 文本编解码。

模块结构::

    boolean    布尔
    integer    整数（I8..I64、U8..U64）
    floating   浮点（SGL / DBL / EXT）
    complex    复数（CSG / CDB / CXT）
    string     String / Path / Tag / Refnum 的安全字符串
    timestamp  时间戳
    enum       枚举
    array      数组
    cluster    簇
    waveform   波形
    convert    按 LabVIEW 类型分派

模块内同名函数以类型名作前缀导出，例如 `encode_integer` / `decode_integer`。
"""

from . import array, boolean, cluster, complex, convert, enum, floating, integer, string
from . import timestamp, waveform
from .array import decode as decode_array
from .array import encode as encode_array
from .boolean import decode as decode_boolean
from .boolean import encode as encode_boolean
from .cluster import decode as decode_cluster
from .cluster import encode as encode_cluster
from .complex import decode as decode_complex
from .complex import encode as encode_complex
from .convert import decode_value, encode_value, from_api_string, to_api_string
from .enum import decode as decode_enum
from .enum import encode as encode_enum
from .floating import decode as decode_floating
from .floating import encode as encode_floating
from .floating import parse as parse_floating
from .integer import decode as decode_integer
from .integer import encode as encode_integer
from .string import decode as decode_string
from .string import encode as encode_string
from .timestamp import decode as decode_timestamp
from .timestamp import encode as encode_timestamp
from .waveform import decode as decode_waveform
from .waveform import encode as encode_waveform

__all__ = [
    "array", "boolean", "cluster", "complex", "convert", "enum", "floating",
    "integer", "string", "timestamp", "waveform",
    "encode_array", "decode_array",
    "encode_boolean", "decode_boolean",
    "encode_cluster", "decode_cluster",
    "encode_complex", "decode_complex",
    "encode_value", "decode_value", "to_api_string", "from_api_string",
    "encode_enum", "decode_enum",
    "encode_floating", "decode_floating", "parse_floating",
    "encode_integer", "decode_integer",
    "encode_string", "decode_string",
    "encode_timestamp", "decode_timestamp",
    "encode_waveform", "decode_waveform",
]

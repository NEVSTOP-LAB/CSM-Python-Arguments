"""CSM API String 的文本用例表（打包方式：API String）。

上游 `CSM-API-String-Arguments-Support` 测试用例演示的文本形式：
布尔字符串对、整数的各种进制与后缀、浮点的工程计数法与单位、时间戳、
枚举的序号写法与部分匹配、数组的括号与分行、簇的 Tag / No-Tag 模式。

每一项是 `Case`：`lvtype` 与 `proto` 是 Python 侧的目标类型与原型值，
`lv_type` / `lv_value` 是 AIXML 里 `Type` 端子（variant 原型）的写法，`text` 是待解码文本。
实测值固化在 `tests/labview_api_string_samples.py` 的 `FORMATS`。
"""

import typing

from csm.arguments import lv_variant as v
from csm.arguments import datatypes as dt


class Case(typing.NamedTuple):
    """一条 API String 文本用例。"""

    key: str
    lvtype: object
    proto: object
    lv_type: object
    lv_value: object
    text: str


def _case(key, lvtype, proto, lv_type, lv_value, text):
    return Case(key, lvtype, proto, lv_type, lv_value, text)


_BOOL_STRINGS = [
    "T", "F", "True", "False", "On", "Off", "Enable", "Disable", "Active", "Inactive",
    "valid", "Invalid", "1", "0", "Open", "Close", "Non-null", "null",
    "TRUE", "off", "ON",
]

_INTEGER_TEXTS = [
    "12345", "0d12345", "0x1234", "0b10101010", "0o777", "1234H", "10101010B", "7777O",
    "10k", "1M", "+5", "-5", "0", "255", "0xFFFFFFFF", "FFH", "7O", "101B", "D",
]

_FLOAT_TEXTS = [
    "1.2345", "1.23E+2", "1.23E-2", "1.23Y", "1.23Z", "1.23E", "1.23P", "1.23T", "1.23G",
    "1.23M", "1.23k", "1.23m", "1.23u", "1.23n", "1.23p", "1.23f", "1.23a", "1.23z",
    "1.23y", "e", "-e", "pi", "-pi", "inf", "+inf", "-inf", "NaN",
    "1.23mA", "1.23 mA", "1.23E+5mA", "1.23E+5 mA", "0", "-2.5", ".5", "5.",
]

_TIMESTAMP_TEXTS = [
    "2023-10-31T14:49:39.597Z",
    "2023-10-31T22:49:39.597+08:00",
    "2023-10-11 22:54:33(%<%Y-%m-%d %H:%M:%S>T)",
]

_ENUM_ITEMS = ["Spring", "Summer", "Autumn", "Winter"]
_ENUM_TEXTS = ["Spring", "summer", "aut", "0x02", "1 == Summer", "0b0011 __ winter",
               "2 == Autumn", "0x03 -- Winter", "3"]

_ARRAY_TEXTS = ["1,2,3", "[1,2,3]", "[1;2;3]", "1,2;3,4", "[1,2;3,4]", "",
                "a,b", "[a,b]", "[a;b]"]

_CLUSTER_FIELDS = [("b", v.Boolean), ("str", v.String), ("n", v.I32),
                   ("sub", v.cluster_of([("b2", v.Boolean), ("k", v.I32)]))]
_CLUSTER_TYPE = "cluster{bool.b,string.str,int32.n,cluster{bool.b2,int32.k}.sub}"
_CLUSTER_PROTO = (False, "x", 0, (False, 0))
_CLUSTER_VALUE = "[false,x,0,[false,0]]"
_CLUSTER_TEXTS = [
    "", "b:On", "{b:On}", "b:On;str:abcdef", "{b:On;str:abcdef}", "sub.b2:On", "b2:On",
    "{sub.k:3}", "k:3", "n:7", "1", "1;abc", "1;abc;7", "1;abc;7;false;9",
    "1;abc;7;false;9;extra", "{n:2;b:On}", "str:x", "0;z;0", "{sub:{b2:On}}",
]

_ENUM_TYPE = v.enum_of(_ENUM_ITEMS, v.TYPE_ENUM_U8)
_ENUM_LV_TYPE = "uint8{%s}" % ",".join(_ENUM_ITEMS)


def built_in_cases():
    """按类型分组的内置文本用例。"""
    cases = []
    for index, text in enumerate(_BOOL_STRINGS):
        cases.append(_case("bool_%02d" % index, v.Boolean, False, "bool", "false", text))
    for index, text in enumerate(_INTEGER_TEXTS):
        cases.append(_case("int_%02d" % index, v.I32, 0, "int32", "0", text))
    for index, text in enumerate(_FLOAT_TEXTS):
        cases.append(_case("dbl_%02d" % index, v.DBL, 0.0, "double", "0", text))
    for index, text in enumerate(_TIMESTAMP_TEXTS):
        cases.append(_case("ts_%02d" % index, v.TimestampType, dt.LVTimestamp(0, 0),
                           "timestamp", "0", text))
    for index, text in enumerate(_ENUM_TEXTS):
        cases.append(_case("enum_%02d" % index, _ENUM_TYPE, 0, _ENUM_LV_TYPE, "0", text))
    for index, text in enumerate(_ARRAY_TEXTS):
        cases.append(_case("arr_i32_%02d" % index, v.array_of(v.I32), [9],
                           "array{int32}", "[9]", text))
        cases.append(_case("arr_str_%02d" % index, v.array_of(v.String), ["x"],
                           "array{string}", "[x]", text))
    cases.append(_case("arr_2d_00", v.array_of(v.I32, 2), [[9]], "array.2{int32}", "[[9]]",
                       "1,2;3,4"))
    cases.append(_case("arr_2d_01", v.array_of(v.I32, 2), [[9]], "array.2{int32}", "[[9]]",
                       "[1,2;3,4]"))
    cases.append(_case("arr_cluster_00", v.array_of(v.cluster_of([("a", v.I32)])), [(9,)],
                       "array{cluster{int32.a}}", "[[9]]", "1;2"))
    for index, text in enumerate(_CLUSTER_TEXTS):
        cases.append(_case("cluster_%02d" % index, v.cluster_of(_CLUSTER_FIELDS),
                           _CLUSTER_PROTO, _CLUSTER_TYPE, _CLUSTER_VALUE, text))
    cases.append(_case("cluster_2d_00", v.cluster_of([("m", v.array_of(v.DBL, 2))]),
                       ([[0.0]],), "cluster{array.2{double}.m}", "[[[0]]]", "m:1,2;3,4"))
    cases.append(_case("error_00",
                       v.cluster_of([("status", v.Boolean), ("code", v.I32),
                                     ("source", v.String)]),
                       dt.LVError(False, 0, "x"),
                       "cluster{bool.status,int32.code,string.source}", "[false,0,x]",
                       "status:TRUE;code:-1;source:boom"))
    return cases


#: 文本里带 `Tag:` 前缀的标量写法（上游注明 Tag 只用于可读性，转换时忽略）
TAGGED_CASES = [
    _case("tag_int", v.I32, 0, "int32", "0", "n:0x10"),
    _case("tag_dbl", v.DBL, 0.0, "double", "0", "n:1.5"),
    _case("tag_bool", v.Boolean, False, "bool", "false", "b:On"),
    _case("tag_string", v.String, "x", "string", "x", "s:a%2Cb"),
]

#: 上游 `Empty String to Typical data types` 演示的语义：空串取原型值
EMPTY_CASES = [
    _case("empty_bool", v.Boolean, True, "bool", "true", ""),
    _case("empty_int", v.I32, 7, "int32", "7", ""),
    _case("empty_dbl", v.DBL, 2.5, "double", "2.5", ""),
    _case("empty_string", v.String, "proto", "string", "proto", ""),
    _case("empty_array", v.array_of(v.I32), [9], "array{int32}", "[9]", ""),
    _case("empty_cluster", v.cluster_of(_CLUSTER_FIELDS), _CLUSTER_PROTO, _CLUSTER_TYPE,
          _CLUSTER_VALUE, ""),
    _case("empty_timestamp", v.TimestampType, dt.LVTimestamp(0, 0), "timestamp", "0", ""),
]

#: 全部文本用例
CASES = built_in_cases() + TAGGED_CASES + EMPTY_CASES

#: 空串时间戳取当前时间，解码结果与 LabVIEW 逐字节比对没有意义
TIMING_CASES = ("empty_timestamp",)

#: `key -> Case`
BY_KEY = dict((item.key, item) for item in CASES)

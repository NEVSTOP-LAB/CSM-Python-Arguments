"""CSM API String 文本编解码与 LabVIEW 实测样本的一致性测试。"""

import datetime

import pytest

import labview_api_samples as samples
from csm.arguments import api, variant
from csm.arguments.datatypes import Error, Timestamp, Waveform
from csm.arguments.errors import ArgumentFormatError

_TYPES = {
    "bool": lambda: variant.Boolean,
    "int32": lambda: variant.I32,
    "uint8": lambda: variant.U8,
    "double": lambda: variant.DBL,
    "string": lambda: variant.String,
    "path": lambda: variant.Path,
    "array{int32}": lambda: variant.array_of(variant.I32),
    "array.2{int32}": lambda: variant.array_of(variant.I32, 2),
    "cluster{uint8.a,int32.b}": lambda: variant.cluster_of([("a", variant.U8), ("b", variant.I32)]),
    "cluster{bool.status,int32.code,string.source}": lambda: variant.cluster_of(
        [("status", variant.Boolean), ("code", variant.I32), ("source", variant.String)]),
    "uint8{alpha,beta,gamma}": lambda: variant.enum_of(["alpha", "beta", "gamma"],
                                                       variant.TYPE_ENUM_U8),
}


def _lvtype(type_key):
    return _TYPES[type_key]()


def _case_id(item):
    return "%s=%s" % (item[0], item[1])


@pytest.mark.parametrize("type_key,value,expected", samples.ENCODE_CASES)
def test_encode_matches_labview(type_key, value, expected):
    """编码结果与 `Data To API String Arguments.vi` 一致。"""
    assert api.to_api_string(value, _lvtype(type_key)) == expected


@pytest.mark.parametrize("value,expected", samples.FLOAT_ENCODE_CASES)
def test_float_encode_matches_labview(value, expected):
    """浮点使用工程计数法，与 LabVIEW 输出逐字符一致。"""
    assert api.to_api_string(value, variant.DBL) == expected


@pytest.mark.parametrize("text,type_key,expected", samples.DECODE_CASES)
def test_decode_matches_labview(text, type_key, expected):
    """解码结果与 `Convert API String Arguments to Data(variant).vi` 一致。"""
    assert api.from_api_string(text, _lvtype(type_key)) == expected


@pytest.mark.parametrize("text,type_key,blob", samples.DECODE_BLOBS)
def test_decode_labview_blob(text, type_key, blob):
    """LabVIEW 解码后产生的 variant blob 能被 Python 还原为同一值。"""
    from csm.arguments import HexStr
    value = HexStr.decode(blob.replace(" ", ""))
    assert value == samples.DECODE_BLOB_VALUES[type_key]


def test_encode_case_round_trip():
    """实测编码样本可解码回原值。"""
    for type_key, value, expected in samples.ENCODE_CASES:
        lvtype = _lvtype(type_key)
        assert api.from_api_string(expected, lvtype, prototype=value) == value


def test_boolean_pairs_both_ways():
    """预定义真假字符串对可双向解码。"""
    from csm.arguments.api import boolean
    for true_text, false_text in boolean.BOOLEAN_PAIRS:
        assert api.from_api_string(true_text, variant.Boolean) is True
        assert api.from_api_string(false_text, variant.Boolean) is False
        assert api.from_api_string(true_text.upper(), variant.Boolean) is True
    assert api.to_api_string(True, variant.Boolean) == "TRUE"
    assert api.to_api_string(False, variant.Boolean) == "FALSE"


def test_empty_string_uses_prototype():
    """空串沿用原型值；时间戳为空串时取当前时间。"""
    assert api.from_api_string("", variant.Boolean, prototype=True) is True
    assert api.from_api_string("", variant.I32, prototype=7) == 7
    assert api.from_api_string("", variant.DBL, prototype=2.5) == 2.5
    moment = api.from_api_string("", variant.TimestampType)
    assert moment.tzinfo is not None


def test_integer_formats():
    """整数支持前缀、后缀与数量级。"""
    cases = {
        "12345": 12345, "0d12345": 12345, "0x1234": 4660, "0b10101010": 170,
        "0o777": 511, "1234H": 4660, "7777O": 4095, "10101010B": 170,
        "10k": 10000, "1M": 1000000,
    }
    for text, expected in cases.items():
        assert api.from_api_string(text, variant.I32) == expected


def test_float_units():
    """浮点单位解析。"""
    from csm.arguments.api import floating
    assert floating.parse("1.23 mA") == (1.23, "mA")
    assert floating.parse("1.23mA") == (0.00123, "A")
    assert floating.parse("1.23E+5mA") == (123000.0, "mA")
    assert floating.parse("1.23E+5 mA") == (123000.0, "mA")


def test_float_special_values():
    """浮点特殊值。"""
    import math
    assert api.from_api_string("pi", variant.DBL) == pytest.approx(math.pi)
    assert api.from_api_string("-pi", variant.DBL) == pytest.approx(-math.pi)
    assert api.from_api_string("e", variant.DBL) == pytest.approx(math.e)
    assert api.from_api_string("inf", variant.DBL) == math.inf
    assert math.isnan(api.from_api_string("NaN", variant.DBL))


def test_enum_partial_and_indexed():
    """枚举部分匹配与带序号写法。"""
    items = ["Spring", "Summer", "Autumn", "Winter"]
    lvtype = variant.enum_of(items, variant.TYPE_ENUM_U8)
    assert api.from_api_string("aut", lvtype) == 2
    assert api.from_api_string("0x01 -- Summer", lvtype) == 1
    assert api.from_api_string("0b0010 __ summer", lvtype) == 1
    assert api.from_api_string("2 == Autumn", lvtype) == 2
    assert api.to_api_string(2, lvtype) == "Autumn"


def test_timestamp_rfc3339_and_format_string():
    """时间戳的 RFC3339 与自定义格式串。"""
    moment = datetime.datetime(2023, 10, 31, 14, 49, 39, 597000, tzinfo=datetime.timezone.utc)
    text = api.to_api_string(moment, variant.TimestampType)
    assert text == "2023-10-31T14:49:39.597Z"
    assert api.from_api_string(text, variant.TimestampType) == moment

    from csm.arguments.api import timestamp
    labview_format = "%<%Y-%m-%d %H:%M:%S>T"
    custom = timestamp.encode(moment, labview_format)
    assert timestamp.decode(custom, labview_format) == moment.replace(microsecond=0)


def test_cluster_tag_and_positional_mode():
    """簇的 Tag 模式与无标签模式。"""
    lvtype = variant.cluster_of([("a", variant.U8), ("b", variant.I32)])
    assert api.from_api_string("{a:1;b:2}", lvtype) == (1, 2)
    assert api.from_api_string("1;2", lvtype) == (1, 2)
    assert api.from_api_string("b:2", lvtype, prototype=(0, 0)) == (0, 2)


def test_nested_cluster_dotted_tag():
    """嵌套簇用 `ParentTag.ChildTag` 书写。"""
    lvtype = variant.cluster_of([
        ("b", variant.Boolean),
        ("str", variant.String),
        ("sub", variant.cluster_of([("b2", variant.Boolean)])),
    ])
    decoded = api.from_api_string("{sub.b2:On}", lvtype)
    assert decoded.sub.b2 is True


def test_2d_and_3d_arrays():
    """多维数组往返。"""
    two = variant.array_of(variant.I32, 2)
    assert api.to_api_string([[1, 2], [3, 4]], two) == "[1,2;3,4]"
    assert api.from_api_string("[1,2;3,4]", two) == [[1, 2], [3, 4]]

    three = variant.array_of(variant.I32, 3)
    value = [[[1], [2]], [[3], [4]]]
    assert api.from_api_string(api.to_api_string(value, three), three, prototype=value) == value


def test_waveform_round_trip():
    """波形按簇语法编解码。"""
    lvtype = variant.waveform_of()
    original = Waveform(t0=Timestamp(10, 0), dt=0.5, Y=[1.0, 2.0])
    text = api.to_api_string(original, lvtype)
    decoded = api.from_api_string(text, lvtype, prototype=original)
    assert decoded.dt == original.dt
    assert list(decoded.Y) == [1.0, 2.0]
    assert decoded.error == Error(False, 0, "")


def test_error_cluster_round_trip():
    """错误簇的簇语法往返。"""
    lvtype = variant.infer(Error(False, 0, ""))
    original = Error(True, -1, "boom")
    text = api.to_api_string(original, lvtype)
    assert text == "{status:TRUE;code:-1;source:boom}"
    assert api.from_api_string(text, lvtype) == original


def test_malformed_text_raises():
    """非法文本抛出 `ArgumentFormatError`。"""
    for text, lvtype in [("0xZZ", variant.I32), ("1+2", variant.I32),
                         ("nope", variant.Boolean), ("alpha", variant.enum_of(["x", "y"]))]:
        with pytest.raises(ArgumentFormatError):
            api.from_api_string(text, lvtype)


def test_infer_target_from_prototype():
    """`target` 可以是原型值，由它推导类型。"""
    assert api.from_api_string("5", 0) == 5
    assert api.from_api_string("On", False) is True
    assert api.from_api_string("abc", "") == "abc"

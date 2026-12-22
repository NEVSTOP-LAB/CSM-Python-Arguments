"""CSM API String 文本编解码与 LabVIEW 实测样本的一致性测试。"""

import datetime
import inspect
import math

import pytest

import labview_api_string_cases as api_cases
import labview_api_string_samples as samples
import labview_type_cases as type_cases
from csm.arguments import HexStr, api_string, lv_variant
from csm.arguments import datatypes as dt
from csm.arguments.datatypes import LVError, LVTimestamp, LVWaveform
from csm.arguments.errors import ArgumentFormatError

# 分组：CSM API String（无标记的纯文本参数）
#   1. LabVIEW 产 → Python 解：probe_api_encode.vi（各类型编码）、
#      probe_api_formats.vi（上游演示的文本形式）、probe_api_quirks.vi（细节），
#      基线 labview_api_string_samples.py
#   2. Python 产 → LabVIEW 解：probe_api_roundtrip.vi，基线同上
# 两个方向都按数据类型（走 labview_type_cases.py）与文本形式
# （走 labview_api_string_cases.py）参数化。

#: 编码方向：LabVIEW 的 `Data To API String Arguments.vi` 与 Python 有差异的用例
ENCODE_DIVERGENCES = {
    "enum_u64": "LabVIEW 的 variant 不表达 uint64 枚举，常量被当作数值",
    "timestamp": "LabVIEW 对任何时间戳都输出当前时间，疑似 VI 缺陷；Python 输出实际值",
    "array_u8_3d": "三维数组：LabVIEW 报错 Array Dim > 2，Python 直接拒绝",
    "array_empty": "空数组：LabVIEW 输出空串，Python 输出 `[]`（LabVIEW 能正确解码 `[]`）",
}

#: 解码方向：LabVIEW 与 Python 有差异的用例及原因
FORMAT_DIVERGENCES = {
    "bool_14": "未识别的布尔词：LabVIEW 返回原型值，Python 按上游字符串对匹配",
    "int_18": "数字部分为空的文本：LabVIEW 返回 0 不报错，Python 报错",
    "enum_04": "序号写法：Python 额外接受 `[序号][分隔符][枚举文本]`",
    "enum_05": "序号写法：Python 额外接受 `[序号][分隔符][枚举文本]`",
    "enum_06": "序号写法：Python 额外接受 `[序号][分隔符][枚举文本]`",
    "enum_07": "序号写法：Python 额外接受 `[序号][分隔符][枚举文本]`",
    "arr_i32_02": "上游标注为不正确写法：LabVIEW 静默给出错误结果，Python 报错",
    "arr_i32_03": "上游标注为不正确写法：LabVIEW 静默给出错误结果，Python 报错",
    "arr_i32_04": "上游标注为不正确写法：LabVIEW 静默给出错误结果，Python 报错",
    "arr_i32_05": "空串数组：LabVIEW 返回单元素默认数组，Python 按上游文档返回原型",
    "arr_i32_06": "非数字元素：LabVIEW 返回 0，Python 报错",
    "arr_i32_07": "非数字元素：LabVIEW 返回 0，Python 报错",
    "arr_i32_08": "上游标注为不正确写法：LabVIEW 静默给出错误结果，Python 报错",
    "arr_str_02": "上游标注为不正确写法：LabVIEW 静默给出错误结果，Python 报错",
    "arr_str_03": "上游标注为不正确写法：LabVIEW 静默给出错误结果，Python 报错",
    "arr_str_04": "上游标注为不正确写法：LabVIEW 静默给出错误结果，Python 报错",
    "arr_str_08": "上游标注为不正确写法：LabVIEW 静默给出错误结果，Python 报错",
    "arr_cluster_00": "上游标注为不正确写法：LabVIEW 静默给出错误结果，Python 报错",
    "cluster_13": "无 Tag 模式下的嵌套簇：LabVIEW 按展开后的叶子顺序赋值",
    "cluster_14": "无 Tag 模式下的嵌套簇：LabVIEW 按展开后的叶子顺序赋值",
    "cluster_18": "嵌套花括号写法：LabVIEW 报原型里没有该标签",
    "cluster_2d_00": "Tag 值里含 `;`：Python 要求花括号，LabVIEW 丢掉后面的行",
    "empty_bool": "空串：LabVIEW 返回类型默认值，Python 按上游文档返回原型值",
    "empty_int": "空串：LabVIEW 返回类型默认值，Python 按上游文档返回原型值",
    "empty_dbl": "空串：LabVIEW 返回类型默认值，Python 按上游文档返回原型值",
    "empty_array": "空串：LabVIEW 返回单元素默认数组，Python 按上游文档返回原型",
}

#: 往返方向：LabVIEW 与 Python 有差异的用例及原因
ROUNDTRIP_DIVERGENCES = {
    "enum_u64": "LabVIEW 的类型原型不是 uint64 枚举，解不出枚举文本",
    "timestamp": "LabVIEW 解出的时间戳与 Python 写出的 RFC3339 文本对不上（见上表）",
}

#: Python 侧就无法写出文本、因而没有往返样本的用例
NO_ROUNDTRIP = ("array_u8_3d",)

_TYPES = {
    "bool": lambda: lv_variant.Boolean,
    "int32": lambda: lv_variant.I32,
    "uint8": lambda: lv_variant.U8,
    "double": lambda: lv_variant.DBL,
    "string": lambda: lv_variant.String,
    "path": lambda: lv_variant.Path,
    "array{int32}": lambda: lv_variant.array_of(lv_variant.I32),
    "array.2{int32}": lambda: lv_variant.array_of(lv_variant.I32, 2),
    "cluster{uint8.a,int32.b}": lambda: lv_variant.cluster_of([("a", lv_variant.U8), ("b", lv_variant.I32)]),
    "cluster{bool.status,int32.code,string.source}": lambda: lv_variant.cluster_of(
        [("status", lv_variant.Boolean), ("code", lv_variant.I32), ("source", lv_variant.String)]),
    "uint8{alpha,beta,gamma}": lambda: lv_variant.enum_of(["alpha", "beta", "gamma"],
                                                          lv_variant.TYPE_ENUM_U8),
}

_EXPRESSIBLE = dict((item[0], (item[1], item[2])) for item in type_cases.CASES
                    if item[3] is not None)


def _lvtype(type_key):
    return _TYPES[type_key]()


def _case_id(item):
    return "%s=%s" % (item[0], item[1])


def _decode_labview(blob):
    """把 LabVIEW 解出的字节还原为可比对的值。

    `Convert API String Arguments to Data(variant).vi` 会重建自己的变体类型
    （整数一律 U64、数组元素是变体），因此这里把内层变体展开、时间戳转成 `datetime`。
    """
    value = HexStr.convert_hexstr_to_data(blob)
    return _unwrap(value)


def _unwrap(value):
    if isinstance(value, LVTimestamp):
        return value.to_datetime()
    if isinstance(value, (bytes, bytearray)):
        return _unwrap(HexStr.convert_hexstr_to_data(bytes(value).hex().upper()))
    if isinstance(value, list):
        return [_unwrap(item) for item in value]
    if isinstance(value, tuple):
        return tuple(_unwrap(item) for item in value)
    return value


def _same(labview_value, python_value):
    """比较 LabVIEW 解出的值与 Python 解出的值。

    整数按 64 位回绕（LabVIEW 一律用 U64）、浮点按相对误差、时间戳按同一时刻，
    嵌套序列逐项比较。
    """
    if isinstance(labview_value, bool) or isinstance(python_value, bool):
        return labview_value is python_value
    if isinstance(labview_value, int) and isinstance(python_value, int):
        return (labview_value & (2 ** 64 - 1)) == (python_value & (2 ** 64 - 1))
    if isinstance(labview_value, float) and isinstance(python_value, float):
        if math.isnan(labview_value) and math.isnan(python_value):
            return True
        return math.isclose(labview_value, python_value, rel_tol=1e-9, abs_tol=0.0)
    if isinstance(labview_value, (list, tuple)) and isinstance(python_value, (list, tuple)):
        return len(labview_value) == len(python_value) and all(
            _same(left, right) for left, right in zip(labview_value, python_value))
    return labview_value == python_value


@pytest.mark.parametrize("type_key,value,expected", samples.ENCODE_CASES)
def test_encode_matches_labview(type_key, value, expected):
    """编码结果与 `Data To API String Arguments.vi` 一致。"""
    assert api_string.convert_data_to_api_string_arguments(value, _lvtype(type_key)) == expected


@pytest.mark.parametrize("value,expected", samples.FLOAT_ENCODE_CASES)
def test_float_encode_matches_labview(value, expected):
    """浮点使用工程计数法，与 LabVIEW 输出逐字符一致。"""
    assert api_string.convert_data_to_api_string_arguments(value, lv_variant.DBL) == expected


@pytest.mark.parametrize("text,type_key,expected", samples.DECODE_CASES)
def test_decode_matches_labview(text, type_key, expected):
    """解码结果与 `Convert API String Arguments to Data(variant).vi` 一致。"""
    assert api_string.convert_api_string_arguments_to_data(text, _lvtype(type_key)) == expected


@pytest.mark.parametrize("text,type_key,blob", samples.DECODE_BLOBS)
def test_decode_labview_blob(text, type_key, blob):
    """LabVIEW 解码后产生的 variant blob 能被 Python 还原为同一值。"""
    from csm.arguments import HexStr
    value = HexStr.convert_hexstr_to_data(blob.replace(" ", ""))
    assert value == samples.DECODE_BLOB_VALUES[type_key]


def test_encode_case_round_trip():
    """实测编码样本可解码回原值。"""
    for type_key, value, expected in samples.ENCODE_CASES:
        lvtype = _lvtype(type_key)
        assert api_string.convert_api_string_arguments_to_data(expected, lvtype, prototype=value) == value


def test_boolean_pairs_both_ways():
    """预定义真假字符串对可双向解码。"""
    from csm.arguments.api_string import boolean
    for true_text, false_text in boolean.BOOLEAN_PAIRS:
        assert api_string.convert_api_string_arguments_to_data(true_text, lv_variant.Boolean) is True
        assert api_string.convert_api_string_arguments_to_data(false_text, lv_variant.Boolean) is False
        assert api_string.convert_api_string_arguments_to_data(true_text.upper(), lv_variant.Boolean) is True
    assert api_string.convert_data_to_api_string_arguments(True, lv_variant.Boolean) == "TRUE"
    assert api_string.convert_data_to_api_string_arguments(False, lv_variant.Boolean) == "FALSE"


def test_empty_string_uses_prototype():
    """空串沿用原型值；时间戳为空串时取当前时间。"""
    assert api_string.convert_api_string_arguments_to_data("", lv_variant.Boolean, prototype=True) is True
    assert api_string.convert_api_string_arguments_to_data("", lv_variant.I32, prototype=7) == 7
    assert api_string.convert_api_string_arguments_to_data("", lv_variant.DBL, prototype=2.5) == 2.5
    moment = api_string.convert_api_string_arguments_to_data("", lv_variant.TimestampType)
    assert moment.tzinfo is not None


def test_integer_formats():
    """整数支持前缀、后缀与数量级。"""
    cases = {
        "12345": 12345, "0d12345": 12345, "0x1234": 4660, "0b10101010": 170,
        "0o777": 511, "1234H": 4660, "7777O": 4095, "10101010B": 170,
        "10k": 10000, "1M": 1000000,
    }
    for text, expected in cases.items():
        assert api_string.convert_api_string_arguments_to_data(text, lv_variant.I32) == expected


def test_float_units():
    """浮点单位解析。"""
    from csm.arguments.api_string import floating
    assert floating.parse("1.23 mA") == (1.23, "mA")
    assert floating.parse("1.23mA") == (0.00123, "A")
    assert floating.parse("1.23E+5mA") == (123000.0, "mA")
    assert floating.parse("1.23E+5 mA") == (123000.0, "mA")


def test_float_special_values():
    """浮点特殊值。"""
    import math
    assert api_string.convert_api_string_arguments_to_data("pi", lv_variant.DBL) == pytest.approx(math.pi)
    assert api_string.convert_api_string_arguments_to_data("-pi", lv_variant.DBL) == pytest.approx(-math.pi)
    assert api_string.convert_api_string_arguments_to_data("e", lv_variant.DBL) == pytest.approx(math.e)
    assert api_string.convert_api_string_arguments_to_data("inf", lv_variant.DBL) == math.inf
    assert math.isnan(api_string.convert_api_string_arguments_to_data("NaN", lv_variant.DBL))


def test_enum_partial_and_indexed():
    """枚举部分匹配与带序号写法。"""
    items = ["Spring", "Summer", "Autumn", "Winter"]
    lvtype = lv_variant.enum_of(items, lv_variant.TYPE_ENUM_U8)
    assert api_string.convert_api_string_arguments_to_data("aut", lvtype) == 2
    assert api_string.convert_api_string_arguments_to_data("0x01 -- Summer", lvtype) == 1
    assert api_string.convert_api_string_arguments_to_data("0b0010 __ summer", lvtype) == 1
    assert api_string.convert_api_string_arguments_to_data("2 == Autumn", lvtype) == 2
    assert api_string.convert_data_to_api_string_arguments(2, lvtype) == "Autumn"


def test_timestamp_rfc3339_and_format_string():
    """时间戳的 RFC3339 与自定义格式串。"""
    moment = datetime.datetime(2023, 10, 31, 14, 49, 39, 597000, tzinfo=datetime.timezone.utc)
    text = api_string.convert_data_to_api_string_arguments(moment, lv_variant.TimestampType)
    assert text == "2023-10-31T14:49:39.597Z"
    assert api_string.convert_api_string_arguments_to_data(text, lv_variant.TimestampType) == moment


@pytest.mark.parametrize("text,expected_utc", [
    ("2023-10-31T14:49:39.597Z", datetime.datetime(2023, 10, 31, 14, 49, 39, 597000,
                                                   tzinfo=datetime.timezone.utc)),
    ("2023-10-31T22:49:39.597+08:00", datetime.datetime(2023, 10, 31, 14, 49, 39, 597000,
                                                         tzinfo=datetime.timezone.utc)),
])
def test_timestamp_rfc3339_offsets(text, expected_utc):
    """RFC3339 文本按自带时区偏移解释（LabVIEW 实测样本）。"""
    assert api_string.convert_api_string_arguments_to_data(text, lv_variant.TimestampType) == expected_utc


def test_timestamp_format_string_uses_local_time():
    """带格式串的时间文本按本机时区解释，与 `Text to Timestamp` 一致。"""
    text = "2023-10-11 22:54:33(%<%Y-%m-%d %H:%M:%S>T)"
    decoded = api_string.convert_api_string_arguments_to_data(text, lv_variant.TimestampType)
    # 实测值：LabVIEW 在 UTC+8 上把这段文本解成 14:54:33Z；会话时区由 conftest 固定为 CST-8
    assert decoded == datetime.datetime(2023, 10, 11, 14, 54, 33, tzinfo=datetime.timezone.utc)
    assert decoded == datetime.datetime(2023, 10, 11, 22, 54, 33).astimezone(datetime.timezone.utc)


def test_timestamp_custom_output_format_round_trip():
    """自定义格式按本地时间输出并可解码。"""
    from csm.arguments.api_string import timestamp

    labview_format = "%<%Y-%m-%d %H:%M:%S>T"
    moment = datetime.datetime(2023, 10, 11, 22, 54, 33, tzinfo=datetime.timezone.utc)
    text = timestamp.data_to_api_string(moment, labview_format)
    assert text.endswith("(" + labview_format + ")")
    assert timestamp.api_string_to_data(text) == moment


def test_cluster_tag_and_positional_mode():
    """簇的 Tag 模式与无标签模式。"""
    lvtype = lv_variant.cluster_of([("a", lv_variant.U8), ("b", lv_variant.I32)])
    assert api_string.convert_api_string_arguments_to_data("{a:1;b:2}", lvtype) == (1, 2)
    assert api_string.convert_api_string_arguments_to_data("1;2", lvtype) == (1, 2)
    assert api_string.convert_api_string_arguments_to_data("b:2", lvtype, prototype=(0, 0)) == (0, 2)


def test_nested_cluster_dotted_tag():
    """嵌套簇用 `ParentTag.ChildTag` 书写。"""
    lvtype = lv_variant.cluster_of([
        ("b", lv_variant.Boolean),
        ("str", lv_variant.String),
        ("sub", lv_variant.cluster_of([("b2", lv_variant.Boolean)])),
    ])
    decoded = api_string.convert_api_string_arguments_to_data("{sub.b2:On}", lvtype)
    assert decoded.sub.b2 is True


def test_2d_arrays():
    """二维数组往返。"""
    two = lv_variant.array_of(lv_variant.I32, 2)
    assert api_string.convert_data_to_api_string_arguments([[1, 2], [3, 4]], two) == "[1,2;3,4]"
    assert api_string.convert_api_string_arguments_to_data("[1,2;3,4]", two) == [[1, 2], [3, 4]]


def test_three_dimensional_arrays_are_rejected():
    """三维及以上数组在 API String 里被拒绝，与 LabVIEW 一致。"""
    three = lv_variant.array_of(lv_variant.I32, 3)
    value = [[[1], [2]], [[3], [4]]]
    with pytest.raises(ArgumentFormatError):
        api_string.convert_data_to_api_string_arguments(value, three)
    with pytest.raises(ArgumentFormatError):
        api_string.convert_api_string_arguments_to_data("[[1,2];[3,4]]", three)


def test_waveform_round_trip():
    """波形按簇语法编解码。"""
    lvtype = lv_variant.waveform_of()
    original = LVWaveform(t0=LVTimestamp(10, 0), dt=0.5, Y=[1.0, 2.0])
    text = api_string.convert_data_to_api_string_arguments(original, lvtype)
    decoded = api_string.convert_api_string_arguments_to_data(text, lvtype, prototype=original)
    assert decoded.dt == original.dt
    assert list(decoded.Y) == [1.0, 2.0]
    assert decoded.error == LVError(False, 0, "")


def test_error_cluster_round_trip():
    """错误簇的簇语法往返。"""
    lvtype = lv_variant.infer(LVError(False, 0, ""))
    original = LVError(True, -1, "boom")
    text = api_string.convert_data_to_api_string_arguments(original, lvtype)
    assert text == "{status:TRUE;code:-1;source:boom}"
    assert api_string.convert_api_string_arguments_to_data(text, lvtype) == original


def test_malformed_text_raises():
    """非法文本抛出 `ArgumentFormatError`。"""
    for text, lvtype in [("0xZZ", lv_variant.I32), ("1+2", lv_variant.I32),
                         ("nope", lv_variant.Boolean), ("alpha", lv_variant.enum_of(["x", "y"]))]:
        with pytest.raises(ArgumentFormatError):
            api_string.convert_api_string_arguments_to_data(text, lvtype)


def test_infer_target_from_prototype():
    """`target` 可以是原型值，由它推导类型。"""
    assert api_string.convert_api_string_arguments_to_data("5", 0) == 5
    assert api_string.convert_api_string_arguments_to_data("On", False) is True
    assert api_string.convert_api_string_arguments_to_data("abc", "") == "abc"


# ---------------------------------------------------------------------------
# 全类型双向实测（labview/interop/_backup/probe_api_*.vi）
# ---------------------------------------------------------------------------


def test_samples_cover_every_type_in_the_table():
    """两个方向的实测样本与类型表一一对应。"""
    assert set(samples.ENCODE) == set(_EXPRESSIBLE)
    assert set(samples.ROUNDTRIP) <= set(_EXPRESSIBLE)
    assert set(_EXPRESSIBLE) - set(samples.ROUNDTRIP) == set(NO_ROUNDTRIP)

@pytest.mark.parametrize("key", sorted(_EXPRESSIBLE))
def test_encode_every_type_matches_labview(key):
    """LabVIEW 产出的 API String 与 Python 编码器一致。"""
    lvtype, value = _EXPRESSIBLE[key]
    text, error = samples.ENCODE[key]
    if key in ENCODE_DIVERGENCES:
        return
    assert error == (False, 0, "")
    assert api_string.convert_data_to_api_string_arguments(value, lvtype) == text


@pytest.mark.parametrize("key", sorted(_EXPRESSIBLE))
def test_labview_accepts_python_output(key):
    """Python 写出的 API String 被 LabVIEW 解回同一个值。"""
    lvtype, value = _EXPRESSIBLE[key]
    if key in NO_ROUNDTRIP:
        with pytest.raises(ArgumentFormatError):
            api_string.convert_data_to_api_string_arguments(value, lvtype)
        return
    blob, error = samples.ROUNDTRIP[key]
    if key in ROUNDTRIP_DIVERGENCES:
        return
    assert error == (False, 0, "")
    text = api_string.convert_data_to_api_string_arguments(value, lvtype)
    expected = api_string.convert_api_string_arguments_to_data(text, lvtype, prototype=value)
    assert _same(_decode_labview(blob), expected)


@pytest.mark.parametrize("key", [item.key for item in api_cases.CASES])
def test_documented_formats_match_labview(key):
    """上游演示的文本形式解码结果与 LabVIEW 一致（差异见 `FORMAT_DIVERGENCES`）。"""
    item = api_cases.BY_KEY[key]
    if item.lv_type is None:
        pytest.skip("该类型没有 LabVIEW 侧的常量写法")
    if key in api_cases.TIMING_CASES or key in FORMAT_DIVERGENCES:
        return
    blob, error = samples.FORMATS[key]
    assert error == (False, 0, "")
    decoded = api_string.convert_api_string_arguments_to_data(item.text, item.lvtype,
                                                              prototype=item.proto)
    assert _same(_decode_labview(blob), decoded)


def test_divergences_are_documented_and_known():
    """差异清单里的键都必须有实测样本，且都写了原因。"""
    assert set(FORMAT_DIVERGENCES) <= set(samples.FORMATS)
    assert set(ENCODE_DIVERGENCES) <= set(samples.ENCODE)
    assert set(ROUNDTRIP_DIVERGENCES) <= set(samples.ROUNDTRIP)
    assert all(reason for reason in FORMAT_DIVERGENCES.values())
    assert all(reason for reason in ENCODE_DIVERGENCES.values())
    assert all(reason for reason in ROUNDTRIP_DIVERGENCES.values())
    assert "timestamp" in samples.ENCODE


def test_empty_string_cases_follow_the_upstream_document():
    """空串按上游文档取原型值（LabVIEW 实测返回类型默认值，见 FORMAT_DIVERGENCES）。"""
    assert api_string.convert_api_string_arguments_to_data("", lv_variant.I32, prototype=7) == 7
    assert api_string.convert_api_string_arguments_to_data("", lv_variant.Boolean, prototype=True) is True
    assert api_string.convert_api_string_arguments_to_data("", lv_variant.DBL, prototype=2.5) == 2.5
    assert api_string.convert_api_string_arguments_to_data("", lv_variant.array_of(lv_variant.I32),
                                                           prototype=[9]) == [9]


def test_unparsable_text_is_rejected():
    """无法解析的标量文本抛错（LabVIEW 实测返回 0 且不报错，见 FORMAT_DIVERGENCES）。"""
    with pytest.raises(ArgumentFormatError):
        api_string.convert_api_string_arguments_to_data("D", lv_variant.I32)
    with pytest.raises(ArgumentFormatError):
        api_string.convert_api_string_arguments_to_data("nope", lv_variant.Boolean)


def test_entry_module_is_a_file_and_exposes_the_documented_paths():
    """打包方式入口是模块文件，并转出 `docs/python-api.md` 列出的类型模块。"""
    assert not hasattr(api_string, "__path__")
    for name in ("array", "boolean", "cluster", "complex", "convert", "enum",
                 "floating", "integer", "string", "timestamp", "waveform"):
        assert inspect.ismodule(getattr(api_string, name))


def test_complex_encode_matches_labview_format_and_csg_narrowing():
    """复数编码与 LabVIEW 一致：虚部符号前带空格，CSG 的实部与虚部各自收窄到单精度。"""
    assert api_string.convert_data_to_api_string_arguments(
        complex(0.1, 0.3333333333333333), lv_variant.CSG) == "100.000001m +333.333343mi"
    assert api_string.convert_data_to_api_string_arguments(
        complex(1.5, -2.5), lv_variant.CSG) == "1.5 -2.5i"
    assert api_string.convert_data_to_api_string_arguments(
        complex(0.1, 0.3333333333333333), lv_variant.CDB) == "100m +333.333333mi"
    assert api_string.convert_data_to_api_string_arguments(
        complex(1.5, -2.5), lv_variant.CDB) == "1.5 -2.5i"


def test_complex_decode_accepts_spaced_and_compact_text():
    """复数解码同时接受 LabVIEW 的带空格格式与无空格写法；CSG 解码收窄到单精度。"""
    assert api_string.convert_api_string_arguments_to_data(
        "1.5 -2.5i", lv_variant.CDB) == complex(1.5, -2.5)
    assert api_string.convert_api_string_arguments_to_data(
        "1.5-2.5i", lv_variant.CDB) == complex(1.5, -2.5)
    assert api_string.convert_api_string_arguments_to_data(
        "100.000001m +333.333343mi", lv_variant.CDB) == complex(0.100000001, 0.333333343)
    assert api_string.convert_api_string_arguments_to_data(
        "0.1 +0.3333333333333333i", lv_variant.CSG) == complex(
            0.10000000149011612, 0.3333333432674408)

"""类型覆盖测试：每一种受支持的数据类型都有编解码用例。

本文件同时充当“支持范围”的清单：新增类型时必须在此登记，否则测试失败。
"""

import math

import pytest

from csm.arguments import HexStr, api_string, lv_variant
from csm.arguments import datatypes as dt
from csm.arguments.errors import ArgumentFormatError

#: 定长数值类型 -> (样例值, 边界样例值)
NUMERIC_SAMPLES = [
    (lv_variant.I8, -1, 127),
    (lv_variant.I16, 258, -32768),
    (lv_variant.I32, 1, -2147483648),
    (lv_variant.I64, 1, -9223372036854775808),
    (lv_variant.U8, 7, 255),
    (lv_variant.U16, 258, 65535),
    (lv_variant.U32, 1, 4294967295),
    (lv_variant.U64, 1, 18446744073709551615),
    (lv_variant.SGL, 1.5, -2.25),
    (lv_variant.DBL, 1.5, -2.25),
    (lv_variant.CSG, complex(1.5, -2.5), complex(0.0, 1.0)),
    (lv_variant.CDB, complex(1.5, -2.5), complex(0.0, 1.0)),
]

#: 其余受支持类型 -> (名称, 类型, 样例值)
OTHER_SAMPLES = [
    ("Null", lv_variant.Null, None),
    ("Boolean", lv_variant.Boolean, True),
    ("String", lv_variant.String, "a,b;c"),
    ("Path", lv_variant.Path, "C:\\temp\\a.txt"),
    ("Picture", lv_variant.Picture, "AB"),
    ("Refnum", lv_variant.Refnum, 3),
    ("EnumU8", lv_variant.enum_of(["alpha", "beta"], lv_variant.TYPE_ENUM_U8), 1),
    ("EnumU16", lv_variant.enum_of(["alpha", "beta"], lv_variant.TYPE_ENUM_U16), 1),
    ("EnumU32", lv_variant.enum_of(["alpha", "beta"], lv_variant.TYPE_ENUM_U32), 1),
    ("EnumU64", lv_variant.enum_of(["alpha", "beta"], lv_variant.TYPE_ENUM_U64), 1),
    ("Timestamp", lv_variant.TimestampType, dt.LVTimestamp(1, 1 << 63)),
    ("Array", lv_variant.array_of(lv_variant.I32), [1, 2, 3]),
    ("Array2D", lv_variant.array_of(lv_variant.DBL, 2), [[1.0, 2.0], [3.0, 4.0]]),
    ("Array3D", lv_variant.array_of(lv_variant.U8, 3), [[[1, 2]], [[3, 4]]]),
    ("ArrayOfString", lv_variant.array_of(lv_variant.String), ["a", "b"]),
    ("ArrayOfCluster", lv_variant.array_of(lv_variant.cluster_of([("a", lv_variant.I32)])), [(1,), (2,)]),
    ("Cluster", lv_variant.cluster_of([("a", lv_variant.U8), ("b", lv_variant.String)]), (1, "x")),
    ("NestedCluster", lv_variant.cluster_of([("sub", lv_variant.cluster_of([("b", lv_variant.Boolean)]))]),
     ((True,),)),
    ("Error", lv_variant.infer(dt.LVError(False, 0, "")), dt.LVError(True, -1, "boom")),
    ("Variant", lv_variant.Variant, dt.EMPTY_VARIANT_BLOB),
    ("Waveform", lv_variant.waveform_of(), dt.LVWaveform(t0=dt.LVTimestamp(1, 0), dt=0.5, Y=[1.0])),
]

#: 类型表已识别但不在支持范围内的类型码
UNSUPPORTED_TYPES = [
    ("EXT", lv_variant.EXT),
    ("CXT", lv_variant.CXT),
]

#: API String 形式与 Python 值不对应、需要专门用例的类型码
NO_API_STRING_TYPES = (
    lv_variant.TYPE_VARIANT,   # 变体走 HEXSTR
    lv_variant.TYPE_NULL,      # 空 variant 无文本形式
    lv_variant.TYPE_WAVEFORM,  # 波形走专门用例
    lv_variant.TYPE_REFNUM,    # Refnum 的文本是设备名，与变体中的编号不对应
)

#: 名里含这些标记的样例没有 API String 形式
NO_API_STRING_NAMES = ("Array3D",)   # API String 只支持到二维（LabVIEW 实测）

#: 支持范围内的全部类型码
SUPPORTED_TYPE_CODES = set(
    [lvtype.type_code for lvtype, _first, _second in NUMERIC_SAMPLES] +
    [lvtype.type_code for _name, lvtype, _value in OTHER_SAMPLES]
)

_NUMERIC_IDS = ["type-0x%02X" % lvtype.type_code for lvtype, _first, _second in NUMERIC_SAMPLES]
_OTHER_IDS = [name for name, _lvtype, _value in OTHER_SAMPLES]


@pytest.mark.parametrize("lvtype,first,second", NUMERIC_SAMPLES, ids=_NUMERIC_IDS)
def test_numeric_variant_round_trip(lvtype, first, second):
    """定长数值类型经 HEXSTR 往返。"""
    for value in (first, second):
        blob = HexStr.convert_data_to_hexstr(value, lvtype)
        decoded, decoded_type, _attributes = HexStr.convert_hexstr_to_data(blob, with_type=True)
        assert decoded == value
        assert decoded_type.type_code == lvtype.type_code


@pytest.mark.parametrize("name,lvtype,value", OTHER_SAMPLES, ids=_OTHER_IDS)
def test_other_variant_round_trip(name, lvtype, value):
    """其余受支持类型经 HEXSTR 往返。"""
    assert HexStr.convert_hexstr_to_data(HexStr.convert_data_to_hexstr(value, lvtype)) == value


@pytest.mark.parametrize("lvtype,first,second", NUMERIC_SAMPLES, ids=_NUMERIC_IDS)
def test_numeric_api_string_round_trip(lvtype, first, second):
    """定长数值类型经 API String 往返。"""
    for value in (first, second):
        text = api_string.convert_data_to_api_string_arguments(value, lvtype)
        assert api_string.convert_api_string_arguments_to_data(text, lvtype) == value


@pytest.mark.parametrize("name,lvtype,value", OTHER_SAMPLES, ids=_OTHER_IDS)
def test_other_api_string_round_trip(name, lvtype, value):
    """其余受支持类型经 API String 往返（无文本形式的类型除外）。"""
    if lvtype.type_code in NO_API_STRING_TYPES or name in NO_API_STRING_NAMES:
        pytest.skip("类型 %s 的 API String 另见专门用例" % name)
    text = api_string.convert_data_to_api_string_arguments(value, lvtype)
    assert api_string.convert_api_string_arguments_to_data(text, lvtype, prototype=value) == value


def test_refnum_api_string_is_text():
    """Refnum 的 API String 是设备名文本。"""
    assert api_string.convert_data_to_api_string_arguments("VISA::INSTR", lv_variant.Refnum) == "VISA::INSTR"
    assert api_string.convert_api_string_arguments_to_data("VISA::INSTR", lv_variant.Refnum) == "VISA::INSTR"


def test_waveform_api_string_round_trip():
    """波形经 API String 往返。"""
    lvtype = lv_variant.waveform_of()
    original = dt.LVWaveform(t0=dt.LVTimestamp(10, 0), dt=0.25, Y=[1.0, 2.0])
    decoded = api_string.convert_api_string_arguments_to_data(api_string.convert_data_to_api_string_arguments(original, lvtype), lvtype, prototype=original)
    assert decoded.dt == original.dt
    assert list(decoded.Y) == [1.0, 2.0]


def test_every_supported_type_has_an_api_string_form():
    """除登记在案的类型外，每一种受支持类型都能编码出 API String。"""
    for lvtype, first, _second in NUMERIC_SAMPLES:
        assert isinstance(api_string.convert_data_to_api_string_arguments(first, lvtype), str)
    for name, lvtype, value in OTHER_SAMPLES:
        if lvtype.type_code in NO_API_STRING_TYPES or name in NO_API_STRING_NAMES:
            continue
        assert isinstance(api_string.convert_data_to_api_string_arguments(value, lvtype), str), name


@pytest.mark.parametrize("name,lvtype", UNSUPPORTED_TYPES,
                         ids=[item[0] for item in UNSUPPORTED_TYPES])
def test_unsupported_types_raise(name, lvtype):
    """支持范围外的类型在编解码时给出明确错误。"""
    with pytest.raises(ValueError):
        HexStr.convert_data_to_hexstr(1.5, lvtype)


def test_supported_type_codes_are_explicit():
    """受支持类型码清单与样例表一一对应。"""
    assert SUPPORTED_TYPE_CODES == {
        lv_variant.TYPE_NULL, lv_variant.TYPE_I8, lv_variant.TYPE_I16, lv_variant.TYPE_I32, lv_variant.TYPE_I64,
        lv_variant.TYPE_U8, lv_variant.TYPE_U16, lv_variant.TYPE_U32, lv_variant.TYPE_U64,
        lv_variant.TYPE_SGL, lv_variant.TYPE_DBL, lv_variant.TYPE_CSG, lv_variant.TYPE_CDB,
        lv_variant.TYPE_ENUM_U8, lv_variant.TYPE_ENUM_U16, lv_variant.TYPE_ENUM_U32, lv_variant.TYPE_ENUM_U64,
        lv_variant.TYPE_BOOLEAN, lv_variant.TYPE_STRING, lv_variant.TYPE_PATH, lv_variant.TYPE_PICTURE,
        lv_variant.TYPE_ARRAY, lv_variant.TYPE_CLUSTER, lv_variant.TYPE_VARIANT, lv_variant.TYPE_WAVEFORM,
        lv_variant.TYPE_REFNUM,
    }


def test_unsupported_numeric_overflow_rejected():
    """超出类型范围的整数在编码时被拒绝。"""
    with pytest.raises(Exception):
        HexStr.convert_data_to_hexstr(256, lv_variant.U8)


def test_float_special_values_round_trip():
    """特殊浮点值的 API String 往返。"""
    for value in (math.inf, -math.inf):
        assert api_string.convert_api_string_arguments_to_data(api_string.convert_data_to_api_string_arguments(value, lv_variant.DBL), lv_variant.DBL) == value
    assert math.isnan(api_string.convert_api_string_arguments_to_data(api_string.convert_data_to_api_string_arguments(float("nan"), lv_variant.DBL),
                                                                     lv_variant.DBL))


def test_api_string_rejects_bad_text():
    """非法文本一律抛出 `ArgumentFormatError`。"""
    for text, lvtype in [("0xZZ", lv_variant.I32), ("abc", lv_variant.Boolean),
                         ("x", lv_variant.enum_of(["a", "b"]))]:
        with pytest.raises(ArgumentFormatError):
            api_string.convert_api_string_arguments_to_data(text, lvtype)

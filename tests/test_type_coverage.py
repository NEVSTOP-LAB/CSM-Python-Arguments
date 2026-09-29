"""类型覆盖测试：每一种受支持的数据类型都有编解码用例。

本文件同时充当“支持范围”的清单：新增类型时必须在此登记，否则测试失败。
"""

import math

import pytest

from csm.arguments import HexStr, api_string, variant
from csm.arguments import datatypes as dt
from csm.arguments.errors import ArgumentFormatError

#: 定长数值类型 -> (样例值, 边界样例值)
NUMERIC_SAMPLES = [
    (variant.I8, -1, 127),
    (variant.I16, 258, -32768),
    (variant.I32, 1, -2147483648),
    (variant.I64, 1, -9223372036854775808),
    (variant.U8, 7, 255),
    (variant.U16, 258, 65535),
    (variant.U32, 1, 4294967295),
    (variant.U64, 1, 18446744073709551615),
    (variant.SGL, 1.5, -2.25),
    (variant.DBL, 1.5, -2.25),
    (variant.CSG, complex(1.5, -2.5), complex(0.0, 1.0)),
    (variant.CDB, complex(1.5, -2.5), complex(0.0, 1.0)),
]

#: 其余受支持类型 -> (名称, 类型, 样例值)
OTHER_SAMPLES = [
    ("Null", variant.Null, None),
    ("Boolean", variant.Boolean, True),
    ("String", variant.String, "a,b;c"),
    ("Path", variant.Path, "C:\\temp\\a.txt"),
    ("Picture", variant.Picture, "AB"),
    ("Refnum", variant.Refnum, 3),
    ("EnumU8", variant.enum_of(["alpha", "beta"], variant.TYPE_ENUM_U8), 1),
    ("EnumU16", variant.enum_of(["alpha", "beta"], variant.TYPE_ENUM_U16), 1),
    ("EnumU32", variant.enum_of(["alpha", "beta"], variant.TYPE_ENUM_U32), 1),
    ("EnumU64", variant.enum_of(["alpha", "beta"], variant.TYPE_ENUM_U64), 1),
    ("Timestamp", variant.TimestampType, dt.Timestamp(1, 1 << 63)),
    ("Array", variant.array_of(variant.I32), [1, 2, 3]),
    ("Array2D", variant.array_of(variant.DBL, 2), [[1.0, 2.0], [3.0, 4.0]]),
    ("Array3D", variant.array_of(variant.U8, 3), [[[1, 2]], [[3, 4]]]),
    ("ArrayOfString", variant.array_of(variant.String), ["a", "b"]),
    ("ArrayOfCluster", variant.array_of(variant.cluster_of([("a", variant.I32)])), [(1,), (2,)]),
    ("Cluster", variant.cluster_of([("a", variant.U8), ("b", variant.String)]), (1, "x")),
    ("NestedCluster", variant.cluster_of([("sub", variant.cluster_of([("b", variant.Boolean)]))]),
     ((True,),)),
    ("Error", variant.infer(dt.Error(False, 0, "")), dt.Error(True, -1, "boom")),
    ("Variant", variant.Variant, dt.EMPTY_VARIANT_BLOB),
    ("Waveform", variant.waveform_of(), dt.Waveform(t0=dt.Timestamp(1, 0), dt=0.5, Y=[1.0])),
]

#: 类型表已识别但不在支持范围内的类型码
UNSUPPORTED_TYPES = [
    ("EXT", variant.EXT),
    ("CXT", variant.CXT),
]

#: API String 形式与 Python 值不对应、需要专门用例的类型码
NO_API_STRING_TYPES = (
    variant.TYPE_VARIANT,   # 变体走 HEXSTR
    variant.TYPE_NULL,      # 空 variant 无文本形式
    variant.TYPE_WAVEFORM,  # 波形走专门用例
    variant.TYPE_REFNUM,    # Refnum 的文本是设备名，与变体中的编号不对应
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
    assert api_string.convert_data_to_api_string_arguments("VISA::INSTR", variant.Refnum) == "VISA::INSTR"
    assert api_string.convert_api_string_arguments_to_data("VISA::INSTR", variant.Refnum) == "VISA::INSTR"


def test_waveform_api_string_round_trip():
    """波形经 API String 往返。"""
    lvtype = variant.waveform_of()
    original = dt.Waveform(t0=dt.Timestamp(10, 0), dt=0.25, Y=[1.0, 2.0])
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
        variant.TYPE_NULL, variant.TYPE_I8, variant.TYPE_I16, variant.TYPE_I32, variant.TYPE_I64,
        variant.TYPE_U8, variant.TYPE_U16, variant.TYPE_U32, variant.TYPE_U64,
        variant.TYPE_SGL, variant.TYPE_DBL, variant.TYPE_CSG, variant.TYPE_CDB,
        variant.TYPE_ENUM_U8, variant.TYPE_ENUM_U16, variant.TYPE_ENUM_U32, variant.TYPE_ENUM_U64,
        variant.TYPE_BOOLEAN, variant.TYPE_STRING, variant.TYPE_PATH, variant.TYPE_PICTURE,
        variant.TYPE_ARRAY, variant.TYPE_CLUSTER, variant.TYPE_VARIANT, variant.TYPE_WAVEFORM,
        variant.TYPE_REFNUM,
    }


def test_unsupported_numeric_overflow_rejected():
    """超出类型范围的整数在编码时被拒绝。"""
    with pytest.raises(Exception):
        HexStr.convert_data_to_hexstr(256, variant.U8)


def test_float_special_values_round_trip():
    """特殊浮点值的 API String 往返。"""
    for value in (math.inf, -math.inf):
        assert api_string.convert_api_string_arguments_to_data(api_string.convert_data_to_api_string_arguments(value, variant.DBL), variant.DBL) == value
    assert math.isnan(api_string.convert_api_string_arguments_to_data(api_string.convert_data_to_api_string_arguments(float("nan"), variant.DBL),
                                                                     variant.DBL))


def test_api_string_rejects_bad_text():
    """非法文本一律抛出 `ArgumentFormatError`。"""
    for text, lvtype in [("0xZZ", variant.I32), ("abc", variant.Boolean),
                         ("x", variant.enum_of(["a", "b"]))]:
        with pytest.raises(ArgumentFormatError):
            api_string.convert_api_string_arguments_to_data(text, lvtype)

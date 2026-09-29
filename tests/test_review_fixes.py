"""代码评审提出的问题的回归测试。

每条用例对应一个曾经存在的缺陷，断言的是修复后的行为。
"""

import datetime

import pytest

from csm.arguments import ErrorStr, HexStr, api_string, lv_variant
from csm.arguments import datatypes as dt
from csm.arguments.api_string import enum as enum_codec
from csm.arguments.errors import ArgumentFormatError

# ---------------------------------------------------------------------------
# 支持范围：EXT / CXT 在两个方向都被拒绝
# ---------------------------------------------------------------------------


@pytest.mark.parametrize("lvtype", [lv_variant.EXT, lv_variant.CXT], ids=lambda item: hex(item.type_code))
def test_unsupported_type_rejected_when_encoding(lvtype):
    """支持范围外的类型在 API String 编码时被拒绝。"""
    with pytest.raises(ArgumentFormatError):
        api_string.convert_data_to_api_string_arguments(1.5, lvtype)


@pytest.mark.parametrize("lvtype", [lv_variant.EXT, lv_variant.CXT], ids=lambda item: hex(item.type_code))
def test_unsupported_type_rejected_when_decoding(lvtype):
    """支持范围外的类型在 API String 解码时被拒绝。"""
    with pytest.raises(ArgumentFormatError):
        api_string.convert_api_string_arguments_to_data("1.5", lvtype)


def test_physical_unit_unsupported_type_rejected():
    """带物理单位的扩展精度类型同样被拒绝。"""
    lvtype = lv_variant.LVNumeric(0x1B)
    with pytest.raises(ArgumentFormatError):
        api_string.convert_data_to_api_string_arguments(1.5, lvtype)


# ---------------------------------------------------------------------------
# 数组必须矩形
# ---------------------------------------------------------------------------


def test_ragged_array_is_rejected():
    """各分支长度不一致的数组在编码时被拒绝，不会写出长度与维数不符的 blob。"""
    two = lv_variant.array_of(lv_variant.I32, 2)
    with pytest.raises(ArgumentFormatError):
        lv_variant.build_blob([[1, 2], [3]], two)


def test_rectangular_array_is_accepted():
    """矩形数组正常编码。"""
    two = lv_variant.array_of(lv_variant.I32, 2)
    value = [[1, 2], [3, 4]]
    assert lv_variant.decode_blob(lv_variant.build_blob(value, two))[0] == value


def test_array_dimension_mismatch_is_rejected():
    """嵌套层数与声明维数不符时被拒绝。"""
    two = lv_variant.array_of(lv_variant.I32, 2)
    with pytest.raises(ArgumentFormatError):
        lv_variant.build_blob([1, 2, 3], two)


# ---------------------------------------------------------------------------
# 内联子 TD 的字段名
# ---------------------------------------------------------------------------


def test_inline_cluster_field_names_survive_parse():
    """`parse_td(build_td(cluster))` 保留字段名。"""
    lvtype = lv_variant.cluster_of([("alpha", lv_variant.U8), ("beta", lv_variant.I32)])
    parsed, _pos, _children = lv_variant.parse_td(lv_variant.build_td(lvtype), 0)
    assert [name for name, _ in parsed.fields] == ["alpha", "beta"]


def test_inline_cluster_round_trip_matches_blob_form():
    """独立 TD 与 blob 记录解析出的字段名一致。"""
    lvtype = lv_variant.cluster_of([("s", lv_variant.String), ("n", lv_variant.I32)], "kclst")
    inline, _pos, _children = lv_variant.parse_td(lv_variant.build_td(lvtype), 0)
    parsed = lv_variant.parse_blob(lv_variant.build_blob(("ab", 1), lvtype))
    assert [name for name, _ in inline.fields] == [name for name, _ in parsed.lvtype.fields]
    assert inline.name == parsed.lvtype.name == "kclst"


def test_waveform_element_type_survives_parse():
    """非 DBL 元素的波形在内联 TD 解析后仍能取到 Y 的元素类型。"""
    lvtype = lv_variant.waveform_of(lv_variant.SGL)
    parsed, _pos, _children = lv_variant.parse_td(lv_variant.build_td(lvtype), 0)
    assert parsed.element.type_code == lv_variant.TYPE_SGL


# ---------------------------------------------------------------------------
# ERRSTR 描述的空白
# ---------------------------------------------------------------------------


@pytest.mark.parametrize("source,expected", [
    ("  lead", "lead"), ("\nlead", "lead"), ("\ttab", "tab"), ("tail  ", "tail"), ("", ""),
])
def test_error_source_whitespace_is_trimmed_on_decode(source, expected):
    """描述编码时原样保留，解码时去掉两端空白（LabVIEW 实测）。"""
    encoded = ErrorStr.convert_error_to_argument(dt.LVError(True, -11, source))
    assert ErrorStr.convert_argument_to_error(encoded) == dt.LVError(True, -11, expected)


def test_error_source_encoded_without_trimming():
    """编码不裁剪描述两端空白。"""
    assert ErrorStr.convert_error_to_argument(dt.LVError(True, 1, "  pad  ")) == \
        "<ErrStr>[Error: 1]  pad  "


# ---------------------------------------------------------------------------
# HEXSTR 的类型标记
# ---------------------------------------------------------------------------


def test_hexstr_rejects_foreign_marker():
    """带其他编码标记时被拒绝，而不是按 HEXSTR 解读。"""
    with pytest.raises(ArgumentFormatError):
        HexStr.convert_hexstr_to_data("<SafeStr>" + "26008000" * 5)


def test_hexstr_accepts_marker_and_bare_hex():
    """`<HEXSTR>` 标记可省略。"""
    argument = HexStr.convert_data_to_hexstr(1, lv_variant.I32)
    assert HexStr.convert_hexstr_to_data(argument) == 1
    assert HexStr.convert_hexstr_to_data(argument[len("<HEXSTR>"):]) == 1


# ---------------------------------------------------------------------------
# 多维空数组
# ---------------------------------------------------------------------------


@pytest.mark.parametrize("ndims", [1, 2])
def test_empty_multidimensional_array_round_trip(ndims):
    """显式空的多维数组解码为 `[]`，不变成 `[[]]`。"""
    lvtype = lv_variant.array_of(lv_variant.I32, ndims)
    assert api_string.convert_api_string_arguments_to_data("[]", lvtype) == []
    assert api_string.convert_data_to_api_string_arguments([], lvtype) == "[]"


def test_empty_one_dimensional_array_round_trip():
    """一维空数组同样往返。"""
    lvtype = lv_variant.array_of(lv_variant.I32)
    assert api_string.convert_api_string_arguments_to_data("[]", lvtype) == []


# ---------------------------------------------------------------------------
# 枚举的序号前缀
# ---------------------------------------------------------------------------


def test_enum_number_prefix_selects_matching_item():
    """按项自带的序号前缀匹配，而不是按项的位置下标。"""
    items = ["10 -- Ten", "20 -- Twenty"]
    lvtype = lv_variant.enum_of(items, lv_variant.TYPE_ENUM_U8)
    assert api_string.convert_api_string_arguments_to_data("10 -- unknown", lvtype) == 0
    assert api_string.convert_api_string_arguments_to_data("20 -- unknown", lvtype) == 1


def test_enum_bare_number_uses_prefix():
    """只写序号时按前缀匹配。"""
    items = ["1- AAA", "5 - BBBB", "9 - CCCC"]
    assert enum_codec.api_string_to_data("5", items) == 1
    assert enum_codec.api_string_to_data("9 - CCCC", items) == 2


def test_enum_name_matching_is_unaffected():
    """按名字匹配的行为不变。"""
    items = ["1- AAA", "5 - BBBB", "9 - CCCC"]
    assert enum_codec.api_string_to_data("AAA", items) == 0
    assert enum_codec.api_string_to_data("ccc", items) == 2


# ---------------------------------------------------------------------------
# 前纪元时间戳
# ---------------------------------------------------------------------------


@pytest.mark.parametrize("moment", [
    datetime.datetime(1900, 6, 1, 12, 0, 0, 250000, tzinfo=datetime.timezone.utc),
    datetime.datetime(1903, 12, 31, 23, 59, 59, 500000, tzinfo=datetime.timezone.utc),
    datetime.datetime(1904, 1, 1, 0, 0, 0, 0, tzinfo=datetime.timezone.utc),
    datetime.datetime(2024, 2, 29, 1, 2, 3, 400000, tzinfo=datetime.timezone.utc),
])
def test_timestamp_before_1904_round_trip(moment):
    """1904 之前的时间戳小数部分非负，并能原样往返。"""
    stamp = dt.LVTimestamp.from_datetime(moment)
    assert stamp.fraction >= 0
    assert stamp.to_datetime() == moment


def test_negative_timestamp_encodes_as_unsigned_fraction():
    """前纪元时间戳经 HEXSTR 往返，小数部分按无符号编码。"""
    moment = datetime.datetime(1900, 6, 1, 12, 0, 0, 250000, tzinfo=datetime.timezone.utc)
    blob = HexStr.convert_data_to_hexstr(moment, lv_variant.TimestampType)
    assert HexStr.convert_hexstr_to_data(blob).to_datetime() == moment


# ---------------------------------------------------------------------------
# 数据区偏移
# ---------------------------------------------------------------------------


@pytest.mark.parametrize("attributes", [(), (("at", None),)])
def test_parse_blob_data_offset_points_at_payload(attributes):
    """`data_offset` 指向数据区起点，与属性表无关。"""
    prepared = []
    for name, _value in attributes:
        prepared.append((name, lv_variant.build_blob(7, lv_variant.I32)))
    blob = lv_variant.build_blob(1, lv_variant.I32, attributes=prepared or None)
    parsed = lv_variant.parse_blob(blob)
    assert blob[parsed.data_offset:parsed.data_offset + len(parsed.data)] == parsed.data
    assert parsed.data == b"\x00\x00\x00\x01"
    assert parsed.data_offset + len(parsed.data) + 4 <= len(blob)

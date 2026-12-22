"""第三轮代码评审提出的问题的回归测试。

覆盖 1 条行内意见（科学计数法按 `precision` 截断）与 4 条此前遗漏项。
"""

import pytest

import labview_samples as samples
from csm.arguments import api_string, lv_variant
from csm.arguments.api_string import floating
from csm.arguments.errors import ArgumentFormatError

# ---------------------------------------------------------------------------
# 1. 科学计数法的精度
# ---------------------------------------------------------------------------


@pytest.mark.parametrize("value", [
    1.23456789e300, -1.23456789e300, 1.2345678901234567e-300,
    1e-40, 5e-324, 1e300, 1.7976931348623157e308,
])
def test_scientific_fallback_is_lossless(value):
    """超出 SI 后缀范围的浮点按最短往返表示输出，不按 `precision` 截断。"""
    text = floating.data_to_api_string(value)
    assert floating.api_string_to_data(text) == value


def test_scientific_fallback_avoids_collision():
    """相邻可表示的值不会因为四舍五入编码成同一文本。"""
    first = 1.23456789e300
    second = 1.23456780e300
    assert floating.data_to_api_string(first) != floating.data_to_api_string(second)


def test_default_and_custom_precision():
    """浮点精度由 C 实现格式化并校验。"""
    assert floating.data_to_api_string(1.23456789) == "1.234568"
    assert floating.data_to_api_string(1.23456789, precision=8) == "1.23456789"
    for precision in (-1, 33, 1.5):
        with pytest.raises(ArgumentFormatError):
            floating.data_to_api_string(1.23456789, precision=precision)


# ---------------------------------------------------------------------------
# 2. 数组解码的维数
# ---------------------------------------------------------------------------


def test_two_dimensional_target_rejects_ragged_text():
    """二维目标不接受行长度不一致的文本。"""
    two = lv_variant.array_of(lv_variant.I32, 2)
    with pytest.raises(ArgumentFormatError):
        api_string.convert_api_string_arguments_to_data("[1,2;3]", two)


def test_two_dimensional_target_accepts_single_column():
    """每行一个元素是合法的二维形状。"""
    two = lv_variant.array_of(lv_variant.I32, 2)
    assert api_string.convert_api_string_arguments_to_data("[1;2;3]", two) == [[1], [2], [3]]


def test_one_dimensional_target_rejects_row_separator():
    """一维目标不接受行分隔符，避免静默降维。"""
    one = lv_variant.array_of(lv_variant.I32)
    with pytest.raises(ArgumentFormatError):
        api_string.convert_api_string_arguments_to_data("[1,2;3,4]", one)


def test_one_dimensional_target_ignores_nested_separator():
    """簇元素内部的分号不属于行分隔符。"""
    one = lv_variant.array_of(lv_variant.cluster_of([("a", lv_variant.U8), ("b", lv_variant.I32)]))
    decoded = api_string.convert_api_string_arguments_to_data("{a:1;b:2},{a:3;b:4}", one)
    assert [tuple(item) for item in decoded] == [(1, 2), (3, 4)]


def test_three_dimensional_target_is_rejected():
    """API String 只支持到二维数组，更高维的目标被拒绝。"""
    three = lv_variant.array_of(lv_variant.I32, 3)
    with pytest.raises(ArgumentFormatError):
        api_string.convert_api_string_arguments_to_data("[1,2;3,4]", three)


# ---------------------------------------------------------------------------
# 3. 带物理单位的数值类型
# ---------------------------------------------------------------------------

#: 带物理单位的 SGL / DBL / EXT / CSG / CDB / CXT
_PHYSICAL_UNIT_CODES = (0x19, 0x1A, 0x1B, 0x1C, 0x1D, 0x1E)


@pytest.mark.parametrize("code", _PHYSICAL_UNIT_CODES, ids=lambda item: hex(item))
def test_physical_unit_types_rejected_when_encoding(code):
    """带物理单位的数值在 API String 编码时被拒绝，与 HEXSTR 的行为一致。"""
    with pytest.raises(ArgumentFormatError):
        api_string.convert_data_to_api_string_arguments(1.5, lv_variant.LVNumeric(code))


@pytest.mark.parametrize("code", _PHYSICAL_UNIT_CODES, ids=lambda item: hex(item))
def test_physical_unit_types_rejected_when_decoding(code):
    """带物理单位的数值在 API String 解码时同样被拒绝。"""
    with pytest.raises(ArgumentFormatError):
        api_string.convert_api_string_arguments_to_data("1.5", lv_variant.LVNumeric(code))


@pytest.mark.parametrize("code", _PHYSICAL_UNIT_CODES, ids=lambda item: hex(item))
def test_physical_unit_types_rejected_by_hexstr(code):
    """variant 层对同一批类型码给出同样的拒绝。"""
    with pytest.raises(ValueError):
        lv_variant.build_blob(1.5, lv_variant.LVNumeric(code))


def test_base_types_still_supported():
    """基础类型不受影响。"""
    assert api_string.convert_data_to_api_string_arguments(1.5, lv_variant.SGL) == "1.5"
    assert api_string.convert_api_string_arguments_to_data("1.5", lv_variant.DBL) == 1.5


# ---------------------------------------------------------------------------
# 4. 整数的取值范围
# ---------------------------------------------------------------------------


@pytest.mark.parametrize("lvtype,value", [
    (lv_variant.U8, 256), (lv_variant.U8, -1), (lv_variant.I8, 128), (lv_variant.I8, -129),
    (lv_variant.U16, 65536), (lv_variant.I16, 32768), (lv_variant.U32, 4294967296),
    (lv_variant.I32, 2147483648), (lv_variant.U64, 2 ** 64), (lv_variant.I64, 2 ** 63),
])
def test_integer_out_of_range_rejected_when_encoding(lvtype, value):
    """编码时拒绝超出声明类型的整数，与 HEXSTR 的宽度检查一致。"""
    with pytest.raises(ArgumentFormatError):
        api_string.convert_data_to_api_string_arguments(value, lvtype)


@pytest.mark.parametrize("lvtype,value", [
    (lv_variant.U8, 0), (lv_variant.U8, 255), (lv_variant.I8, -128), (lv_variant.I8, 127),
    (lv_variant.U64, 2 ** 64 - 1), (lv_variant.I64, -(2 ** 63)),
])
def test_integer_boundary_values_accepted(lvtype, value):
    """边界值正常编码。"""
    assert api_string.convert_api_string_arguments_to_data(
        api_string.convert_data_to_api_string_arguments(value, lvtype), lvtype) == value


@pytest.mark.parametrize("lvtype,text,expected", [
    (lv_variant.U8, "256", 256), (lv_variant.U8, "-1", -1), (lv_variant.I8, "128", 128),
    (lv_variant.U16, "65536", 65536),
])
def test_integer_decode_does_not_range_check(lvtype, text, expected):
    """解码与实测的 `Convert API String Arguments to Data` 一致：不校验取值范围。"""
    assert api_string.convert_api_string_arguments_to_data(text, lvtype) == expected


# ---------------------------------------------------------------------------
# 5. lv_variant 的公开面
# ---------------------------------------------------------------------------


def test_variant_exports_namedtuple_type():
    """`lv_variant.namedtuple_type` 可用（`docs/python-api.md` 按其公开路径描述）。"""
    factory = lv_variant.namedtuple_type(["alpha", "beta"])
    assert factory(1, 2).alpha == 1
    assert factory(1, 2).beta == 2


def test_variant_namedtuple_type_is_in_all():
    """导出的名字在 `__all__` 中登记。"""
    assert "namedtuple_type" in lv_variant.__all__


def test_variant_namedtuple_type_sanitizes_names():
    """字段名不可用时做标识符化处理。"""
    factory = lv_variant.namedtuple_type(["a b", "1c", ""])
    assert factory(1, 2, 3)._fields == ("a_b", "f1c", "field2")

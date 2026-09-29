"""第二轮代码评审提出的问题的回归测试。

覆盖 1 条新意见（记录表链接出的类型深度不受 `MAX_NESTING` 约束）与 8 条此前遗漏项。
"""

import datetime

import pytest

import labview_samples as samples
from csm.arguments import HexStr, api_string, lv_variant
from csm.arguments.api_string import floating, timestamp
from csm.arguments.errors import ArgumentFormatError
from csm.arguments.lv_variant import bounds


def _nested_empty_arrays(levels):
    """构造 `levels` 层互相嵌套的空数组记录表。"""
    records = ["00040000"]                      # [0] Null
    for index in range(1, levels + 1):
        records.append("000C00400001FFFFFFFF%04X" % (index - 1))
    body = "".join(records)
    return bytes.fromhex("26008000" + "%08X" % len(records) + body
                         + "%04X%04X" % (1, len(records) - 1)
                         + "00000000" + "00000000")


# ---------------------------------------------------------------------------
# 1. 记录表链接出的类型深度
# ---------------------------------------------------------------------------


def test_record_chain_depth_is_limited():
    """记录表链接出的类型嵌套超过上限时被拒绝，不递归到栈溢出。"""
    with pytest.raises(ArgumentFormatError):
        lv_variant.parse_blob(_nested_empty_arrays(bounds.MAX_NESTING + 8))


def test_record_chain_within_limit_is_accepted():
    """上限以内的记录表链接正常解析。"""
    parsed = lv_variant.parse_blob(_nested_empty_arrays(3))
    assert parsed.lvtype.type_code == lv_variant.TYPE_ARRAY
    assert parsed.lvtype.ndims == 1


def test_deeply_nested_variant_records_rejected_by_size():
    """`blob_size` 走同一条链接路径，同样拒绝过深的记录表。"""
    with pytest.raises(ArgumentFormatError):
        lv_variant.blob_size(_nested_empty_arrays(bounds.MAX_NESTING + 8), 0)


# ---------------------------------------------------------------------------
# 2. API String 的多维数组
# ---------------------------------------------------------------------------


def test_api_string_rejects_ragged_array():
    """非矩形值不生成 API String，与二进制编码一致。"""
    two = lv_variant.array_of(lv_variant.I32, 2)
    with pytest.raises(ArgumentFormatError):
        api_string.convert_data_to_api_string_arguments([[1, 2], [3]], two)


def test_api_string_rejects_insufficient_nesting():
    """嵌套层数不足声明维数时被拒绝。"""
    two = lv_variant.array_of(lv_variant.I32, 2)
    with pytest.raises(ArgumentFormatError):
        api_string.convert_data_to_api_string_arguments([1, 2, 3], two)


def test_api_string_rejects_over_nesting():
    """嵌套层数超过声明维数时被拒绝。"""
    one = lv_variant.array_of(lv_variant.I32)
    with pytest.raises(ArgumentFormatError):
        api_string.convert_data_to_api_string_arguments([[1, 2]], one)


def test_api_string_rectangular_arrays_still_work():
    """矩形数组不受影响。"""
    two = lv_variant.array_of(lv_variant.I32, 2)
    assert api_string.convert_data_to_api_string_arguments([[1, 2], [3, 4]], two) == "[1,2;3,4]"
    assert api_string.convert_data_to_api_string_arguments([1, 2, 3], lv_variant.array_of(lv_variant.I32)) == \
        "[1,2,3]"


# ---------------------------------------------------------------------------
# 3. 浮点的取值范围
# ---------------------------------------------------------------------------


@pytest.mark.parametrize("value", [1e-40, 1e-300, 1e300, 1e27, -1e-40, 5e-324])
def test_float_outside_si_range_round_trip(value):
    """超出 SI 后缀范围的浮点改用科学计数法，往返不丢值。"""
    text = floating.data_to_api_string(value)
    assert floating.api_string_to_data(text) == value


@pytest.mark.parametrize("value,expected", [(1e-24, "1y"), (100.0, "100"), (0.1, "100m"),
                                            (1e24, "1Y")])
def test_float_inside_si_range_keeps_engineering_form(value, expected):
    """SI 后缀范围内的浮点仍用工程计数法。"""
    assert floating.data_to_api_string(value) == expected


def test_float_small_value_survives_hexstr():
    """极小浮点经 HEXSTR 往返不变成 0。"""
    assert HexStr.convert_hexstr_to_data(
        HexStr.convert_data_to_hexstr(1e-40, lv_variant.DBL)) == 1e-40


# ---------------------------------------------------------------------------
# 4. 时间戳的时区偏移
# ---------------------------------------------------------------------------


@pytest.mark.parametrize("text", [
    "2023-10-31T14:49:39+99:99",
    "2023-10-31T14:49:39+24:00",
    "2023-10-31T14:49:39-00:60",
])
def test_timestamp_offset_out_of_range(text):
    """时区偏移的分量越界时被拒绝，而不是被归一化。"""
    with pytest.raises(ArgumentFormatError):
        timestamp.api_string_to_data(text)


@pytest.mark.parametrize("text", [
    "9999-12-31T23:59:59-23:59",
    "0001-01-01T00:00:00+23:59",
])
def test_timestamp_offset_overflow_is_format_error(text):
    """加上偏移后超出 datetime 范围时给出格式错误，不泄漏 OverflowError。"""
    with pytest.raises(ArgumentFormatError):
        timestamp.api_string_to_data(text)


def test_timestamp_valid_offsets_still_work():
    """合法偏移不受影响。"""
    moment = timestamp.api_string_to_data("2023-10-31T22:49:39.597+08:00")
    assert moment == datetime.datetime(2023, 10, 31, 14, 49, 39, 597000,
                                       tzinfo=datetime.timezone.utc)
    assert timestamp.api_string_to_data("2023-10-31T14:49:39Z") == \
        datetime.datetime(2023, 10, 31, 14, 49, 39, tzinfo=datetime.timezone.utc)


# ---------------------------------------------------------------------------
# 5~7. blob 头部不变量
# ---------------------------------------------------------------------------


def _roots_offset(blob):
    """返回 blob 中 `n_roots` 字段的偏移。"""
    return lv_variant.parse_blob(blob).data_offset - 4


def test_blob_rejects_root_count():
    """`n_roots` 不为 1 时被拒绝。"""
    blob = bytearray(lv_variant.build_blob(1, lv_variant.I32))
    offset = _roots_offset(bytes(blob))
    blob[offset:offset + 2] = b"\x00\x02"
    with pytest.raises(ArgumentFormatError):
        lv_variant.parse_blob(bytes(blob))


def test_blob_rejects_link_count():
    """`n_links` 与记录数不匹配时被拒绝。"""
    blob = bytearray(lv_variant.build_blob(1, lv_variant.I32))
    offset = _roots_offset(bytes(blob))
    blob[offset + 2:offset + 4] = b"\x00\x05"
    with pytest.raises(ArgumentFormatError):
        lv_variant.parse_blob(bytes(blob))


def test_blob_size_validates_cookie():
    """`blob_size` 校验 cookie，嵌套 blob 的 cookie 被改写时能被发现。"""
    inner = lv_variant.build_blob(1, lv_variant.I32)
    outer = lv_variant.build_blob(inner, lv_variant.Variant)
    offset = lv_variant.parse_blob(outer).data_offset
    broken = bytearray(outer)
    broken[offset:offset + 4] = b"\x00\x00\x00\x00"
    with pytest.raises(ArgumentFormatError):
        lv_variant.blob_size(bytes(broken), 0)
    with pytest.raises(ArgumentFormatError):
        lv_variant.parse_blob(bytes(broken))


def test_blob_size_validates_roots_links():
    """`blob_size` 校验 `n_roots` / `n_links`。"""
    blob = bytearray(lv_variant.build_blob(1, lv_variant.I32))
    offset = _roots_offset(bytes(blob))
    blob[offset:offset + 2] = b"\x00\x03"
    with pytest.raises(ArgumentFormatError):
        lv_variant.blob_size(bytes(blob), 0)


def test_valid_blob_metadata_is_accepted():
    """合法 blob 的头部不变量通过。"""
    for sample in samples.SAMPLES:
        parsed = lv_variant.parse_blob(sample["blob"])
        assert parsed.size == len(sample["blob"])


# ---------------------------------------------------------------------------
# 8. 数组类型的推导
# ---------------------------------------------------------------------------


@pytest.mark.parametrize("value,ndims", [
    ([1, 2, 3], 1),
    ([[1, 2], [3, 4]], 2),
    ([[[1]]], 3),
    ([[[[1, 2]]], [[[3, 4]]]], 4),
])
def test_infer_nested_array_dimensions(value, ndims):
    """任意深度的嵌套都推导为对应维数的数组，元素类型是最内层标量。"""
    lvtype = lv_variant.infer(value)
    assert lvtype.ndims == ndims
    assert not isinstance(lvtype.element, lv_variant.LVArray)


def test_infer_empty_nested_array():
    """空值仍推导为一维空数组。"""
    assert lv_variant.infer([]).ndims == 1
    assert lv_variant.infer([[], []]).ndims == 2


def test_infer_rejects_ragged_value():
    """非矩形的值在推导阶段就被拒绝。"""
    with pytest.raises(ArgumentFormatError):
        lv_variant.infer([[1, 2], [3]])


def test_inferred_3d_array_round_trip():
    """推导出的三维数组类型可正常编解码。"""
    value = [[[1, 2]], [[3, 4]]]
    lvtype = lv_variant.infer(value)
    assert lv_variant.decode_blob(lv_variant.build_blob(value, lvtype))[0] == value


# ---------------------------------------------------------------------------
# 9. 0x54 的子类型
# ---------------------------------------------------------------------------


def _patch_subtype(blob, value):
    """把 blob 中第一条 0x54 记录的子类型改成 `value`。"""
    broken = bytearray(blob)
    offset = 0
    count = int.from_bytes(broken[4:8], "big")
    cursor = 8
    for _ in range(count):
        size = int.from_bytes(broken[cursor:cursor + 2], "big")
        if broken[cursor + 3] == lv_variant.TYPE_WAVEFORM:
            broken[cursor + 4:cursor + 6] = value.to_bytes(2, "big")
            return bytes(broken)
        cursor += size
    raise AssertionError("blob 中没有 0x54 记录")


@pytest.mark.parametrize("key", ["wf", "ts"])
@pytest.mark.parametrize("subtype", [0x0000, 0x0001, 0x0002, 0x0004, 0xFFFF])
def test_unsupported_waveform_subtype_rejected(key, subtype):
    """0x54 的非 0x0003 / 0x0006 子类型被拒绝，而不是被当成波形接受。"""
    blob = _patch_subtype(samples.BY_KEY[key]["blob"], subtype)
    with pytest.raises(ArgumentFormatError):
        lv_variant.parse_blob(blob)


@pytest.mark.parametrize("key", ["wf", "ts"])
def test_supported_subtypes_still_accepted(key):
    """0x0003 与 0x0006 仍能解析。"""
    sample = samples.BY_KEY[key]
    assert lv_variant.parse_blob(sample["blob"]).lvtype.sub_type == \
        (lv_variant.SUBTYPE_WAVEFORM if key == "wf" else lv_variant.SUBTYPE_TIMESTAMP)

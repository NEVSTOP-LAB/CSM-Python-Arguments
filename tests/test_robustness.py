"""边界输入的健壮性：非法取值与畸形字节流一律以 `ArgumentFormatError` 拒绝。

覆盖两件事：

* 编码方向：任意类型码配上不合适的值，只允许抛 `ArgumentFormatError`（不得漏出
  `struct.error`、`TypeError`、`OverflowError` 等）。
* 解码方向：由 LabVIEW 传来的字节流被截断、翻转或随机化后，只允许正常返回或抛
  `ArgumentFormatError`；不得越界、不得因声明的计数过大而大块分配或长时间循环。
"""

import random

import pytest

from csm.arguments import api_string
from csm.arguments import datatypes as dt
from csm.arguments.api_string import convert as cv
from csm.arguments.errors import ArgumentFormatError
from csm.arguments.lv_variant import blob as blob_codec
from csm.arguments.lv_variant import data as data_codec
from csm.arguments.lv_variant import lvtype as lv
from csm.arguments.lv_variant import typedef as td_codec

from labview_samples import SAMPLES

NUMERIC_CODES = (0x01, 0x02, 0x03, 0x04, 0x05, 0x06, 0x07, 0x08,
                 0x09, 0x0A, 0x0B, 0x0C, 0x0D, 0x0E, 0x21, 0x70)

ENUM_CODES = (0x15, 0x16, 0x17, 0x18)


def _types():
    """每个类型码对应的合法类型对象。"""
    table = {}
    for code in NUMERIC_CODES:
        table["0x%02X" % code] = lv.numeric_of(code)
    table["0x00"] = lv.LVNull()
    for code in ENUM_CODES:
        table["0x%02X" % code] = lv.enum_of(["a", "b"], code)
    table["0x30"] = lv.LVString()
    table["0x32"] = lv.LVString(0x32)
    table["0x33"] = lv.LVString(0x33)
    table["0x40"] = lv.array_of(lv.numeric_of(0x03), 1)
    table["0x40x2"] = lv.array_of(lv.numeric_of(0x03), 2)
    table["0x40c"] = lv.array_of(lv.cluster_of([("x", lv.numeric_of(0x03))], "C"), 1)
    table["0x50"] = lv.cluster_of([("x", lv.numeric_of(0x03))], "C")
    table["0x50b"] = lv.cluster_of([("x", lv.numeric_of(0x03)), ("y", lv.numeric_of(0x0A))], "D")
    table["0x50e"] = lv.cluster_of([], "E")
    table["0x53"] = lv.LVVariant()
    table["0x54"] = lv.LVTimestamp()
    table["0x54wf"] = lv.waveform_of(lv.numeric_of(0x0A))
    return table


BAD_VALUES = [None, "5", 5, 1.5, -1, 1e300, object(), b"x", [], {}, (1, 2), True, "",
              "abc", -1e300, [1, 2], {"x": 1}, complex(1, 2), [1, [2, 3]], 2 ** 70,
              float("nan"), float("inf"), (1.0, 2.0, [1.0])]

BAD_TEXTS = ["", "  ", "abc", "1.2.3", "1e", "9" * 26, "2020-13-45T99:99:99", "-", "+",
             "i", "---", "1,2,3", "TRUEish", "1+2", "0x10", "\t", "%25", "<HEXSTR>",
             "[1,2", "]", ";"]


@pytest.mark.parametrize("name", sorted(_types()))
def test_bad_value_never_raises_bare_exception(name):
    """任意不合适的值只允许抛 ArgumentFormatError。"""
    lvt = _types()[name]
    for value in BAD_VALUES:
        for call in (lambda: data_codec.encode_data(lvt, value),
                     lambda: cv.data_to_api_string(value, lvt),
                     lambda: api_string.convert_data_to_api_string_arguments(value, lvt)):
            try:
                call()
            except ArgumentFormatError:
                pass


@pytest.mark.parametrize("name", sorted(_types()))
def test_bad_text_never_raises_bare_exception(name):
    """任意畸形文本只允许抛 ArgumentFormatError。"""
    lvt = _types()[name]
    for text in BAD_TEXTS:
        for call in (lambda: cv.api_string_to_data(text, lvt),
                     lambda: api_string.convert_api_string_arguments_to_data(text, lvt)):
            try:
                call()
            except ArgumentFormatError:
                pass


def _blob_cases():
    """每个真实样本的逐长度截断与逐字节翻转。"""
    cases = []
    for sample in SAMPLES:
        raw = bytes(sample["blob"])
        for cut in range(len(raw) + 1):
            cases.append(raw[:cut])
        for index in range(len(raw)):
            for mask in (0x01, 0x80, 0xFF):
                mutated = bytearray(raw)
                mutated[index] ^= mask
                cases.append(bytes(mutated))
    return cases


@pytest.mark.parametrize("decoder", [blob_codec.parse_blob, blob_codec.decode_blob,
                                     lambda raw: blob_codec.blob_size(raw, 0),
                                     lambda raw: td_codec.parse_td(raw, 0)])
def test_truncated_and_mutated_blobs_are_rejected_cleanly(decoder):
    """真实样本被截断或翻转后不得越界，也不得漏出其他异常。"""
    for raw in _blob_cases():
        try:
            decoder(raw)
        except ArgumentFormatError:
            pass


def test_truncated_data_area_is_rejected_cleanly():
    """数据区被截断后不得越界读取。"""
    for sample in SAMPLES:
        raw = bytes(sample["data"])
        for cut in range(len(raw) + 1):
            try:
                data_codec.decode_data(sample["lvtype"], raw[:cut], 0)
            except ArgumentFormatError:
                pass


def test_truncated_type_descriptor_is_rejected_cleanly():
    """类型描述被截断后不得越界读取。"""
    for sample in SAMPLES:
        raw = bytes(sample["td"])
        for cut in range(len(raw) + 1):
            try:
                td_codec.parse_td(raw[:cut], 0)
            except ArgumentFormatError:
                pass


def test_random_and_oversized_counters_are_rejected_cleanly():
    """随机字节与极大的计数字段一律以 ArgumentFormatError 拒绝。"""
    random.seed(20260101)
    cases = [bytes(random.getrandbits(8) for _ in range(random.randint(0, 64)))
             for _ in range(2000)]
    cases += [bytes.fromhex("26008000")
              + bytes(random.getrandbits(8) for _ in range(random.randint(4, 96)))
              for _ in range(2000)]
    for filler in (b"\xff\xff\xff\xff", b"\x7f\xff\xff\xff", b"\x80\x00\x00\x00"):
        for prefix in (b"", bytes.fromhex("26008000")):
            for count in range(1, 5):
                cases.append(prefix + filler * count + b"\x00" * 16)
    for raw in cases:
        for decoder in (blob_codec.parse_blob, blob_codec.decode_blob,
                        lambda value: blob_codec.blob_size(value, 0),
                        lambda value: td_codec.parse_td(value, 0)):
            try:
                decoder(raw)
            except ArgumentFormatError:
                pass


def test_oversized_declared_count_does_not_allocate():
    """声明了 2^31-1 个元素的数据区必须在分配前被拒绝。"""
    lvt = lv.array_of(lv.numeric_of(0x03), 1)
    raw = b"\x7f\xff\xff\xff" + b"\x00" * 16
    with pytest.raises(ArgumentFormatError):
        data_codec.decode_data(lvt, raw, 0)


@pytest.mark.parametrize("value,code", [
    (1.5, 0x03), ("5", 0x03), (None, 0x03), (256, 0x05), (-1, 0x05),
    (128, 0x01), (-129, 0x01), (None, 0x0A), ("abc", 0x0A),
])
def test_bad_scalar_value_is_reported_as_argument_error(value, code):
    """标量取值不合法时给出 ArgumentFormatError，而不是 struct 或类型错误。"""
    lvt = lv.numeric_of(code)
    with pytest.raises(ArgumentFormatError):
        data_codec.encode_data(lvt, value)


@pytest.mark.parametrize("value", [float("nan"), 1e300])
def test_bad_timestamp_value_is_reported_as_argument_error(value):
    """时间戳取值不合法时给出 ArgumentFormatError。"""
    with pytest.raises(ArgumentFormatError):
        data_codec.encode_data(lv.LVTimestamp(), value)


def test_single_precision_value_is_narrowed_not_rejected():
    """超出单精度范围的值按 IEEE754 收窄为 ±inf。"""
    lvt = lv.numeric_of(0x09)
    assert data_codec.encode_data(lvt, 1e300) == data_codec.encode_data(lvt, float("inf"))
    assert data_codec.encode_data(lvt, -1e300) == data_codec.encode_data(lvt, float("-inf"))


def test_cluster_arity_mismatch_is_reported():
    """簇的字段个数与值不符时给出 ArgumentFormatError。"""
    lvt = lv.cluster_of([("x", lv.numeric_of(0x03)), ("y", lv.numeric_of(0x03))], "Pt")
    for value in (None, (1,), (1, 2, 3), 5, {"x": 1}, {"x": 1, "y": 2, "z": 3}):
        with pytest.raises(ArgumentFormatError):
            data_codec.encode_data(lvt, value)


def test_unsupported_type_code_is_reported():
    """支持范围外的类型码以 ArgumentFormatError 报告。"""
    for code in (0x0B, 0x0E, 0x19):
        lvt = lv.LVNumeric(code)
        with pytest.raises(ArgumentFormatError):
            data_codec.encode_data(lvt, 0)
        with pytest.raises(ArgumentFormatError):
            data_codec.decode_data(lvt, b"\x00" * 32, 0)


def test_timestamp_out_of_range_is_reported():
    """超出 int64 秒数范围或无法由 datetime 表示的时刻被拒绝。"""
    for value in (1e300, -1e300, float("nan"), float("inf")):
        with pytest.raises(ArgumentFormatError):
            dt.timestamp_of(value)


@pytest.mark.parametrize("value", [
    b"\x00", b"\xde\xad\xbe\xef", b"\x26\x00\x80\x00", b"\x26\x00\x80\x00" + b"\x00" * 8,
])
def test_malformed_variant_bytes_are_rejected(value):
    """变体值只接受完整合法的 variant blob，不产出读不回来的数据区。"""
    with pytest.raises(ArgumentFormatError):
        lv.variant_blob_bytes(value)


def test_empty_variant_bytes_mean_no_value():
    """空字节与空 blob 常量等价。"""
    assert lv.variant_blob_bytes(b"") == dt.EMPTY_VARIANT_BLOB
    assert lv.variant_blob_bytes(None) == dt.EMPTY_VARIANT_BLOB
    assert lv.variant_blob_bytes(dt.EMPTY_VARIANT_BLOB) == dt.EMPTY_VARIANT_BLOB


def test_waveform_with_malformed_attributes_is_rejected():
    """波形 attributes 不是合法 variant blob 时被拒绝。"""
    node = lv.waveform_of(lv.numeric_of(0x0A))
    value = dt.LVWaveform(t0=dt.LVTimestamp(0, 0), dt=0.1, Y=[1.0], attributes=b"\xde\xad\xbe\xef")
    with pytest.raises(ArgumentFormatError):
        data_codec.encode_data(node, value)


def test_waveform_round_trip_keeps_attributes():
    """合法的 attributes 可以完整回读。"""
    node = lv.waveform_of(lv.numeric_of(0x0A))
    value = dt.LVWaveform(t0=dt.LVTimestamp(0, 0), dt=0.1, Y=[1.0, 2.0],
                          attributes=dt.EMPTY_VARIANT_BLOB)
    decoded, _offset = data_codec.decode_data(node, data_codec.encode_data(node, value), 0)
    assert decoded.attributes == dt.EMPTY_VARIANT_BLOB


def test_encoder_never_produces_a_blob_the_decoder_refuses():
    """24 个 LabVIEW 实测样本的数据区都能按原类型还原为同样的字节。"""
    for sample in SAMPLES:
        assert data_codec.encode_data(sample["lvtype"], sample["value"]) == bytes(sample["data"])
        decoded, _offset = data_codec.decode_data(sample["lvtype"], bytes(sample["data"]), 0)
        assert data_codec.encode_data(sample["lvtype"], decoded) == bytes(sample["data"])

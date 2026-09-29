"""variant 解析的边界安全测试。

数据由 LabVIEW 经 CSM 参数送进来，可能被截断或被人为构造。这里逐类构造异常输入，要求解析
一律以 `ArgumentFormatError`（或它的基类 `ValueError`）拒绝：

- 不越界读取、不抛 `struct.error` / `IndexError` / `RecursionError`；
- 不因为声明的计数过大而长时间循环或分配内存。
"""

import time

import pytest

import labview_samples as samples
from csm.arguments import lv_variant as V
from csm.arguments.errors import ArgumentFormatError

COOKIE = "26008000"

#: 人为构造的异常 blob：`(说明, 十六进制)`
MALFORMED = [
    ("记录数声明为 0xFFFFFFFF",
     COOKIE + "FFFFFFFF"),
    ("记录长度越过输入结尾",
     COOKIE + "00000001" + "FFFF0003"),
    ("数组元素个数极大且元素数据区长度可能为 0",
     COOKIE + "00000002"
     + "00040000"                            # [0] Null
     + "000C00400001FFFFFFFF0000"            # [1] Array(Null)
     + "00010001" + "7FFFFFFF" + "00000000"),
    ("数组元素个数极大且元素为定长",
     COOKIE + "00000002"
     + "0005000300"                          # [0] I32
     + "000C00400001FFFFFFFF0000"            # [1] Array(I32)
     + "00010001" + "0FFFFFFF" + "00000000"),
    ("文本长度为负",
     COOKIE + "00000001" + "00080030FFFFFFFF" + "00010000" + "FFFFFFFF" + "00000000"),
    ("数组维度尺寸为负",
     COOKIE + "00000002" + "0005000300" + "000C00400001FFFFFFFF0000"
     + "00010001" + "FFFFFFFF" + "00000000"),
    ("记录引用了自身",
     COOKIE + "00000001" + "0008005000010000" + "00010000" + "00000000"),
    ("属性个数超过上限",
     COOKIE + "00000001" + "0005000300" + "00010000" + "00000001" + "FFFFFFFF"),
    ("簇字段数远超记录长度",
     COOKIE + "00000001" + "0008005027100000" + "00010000" + "00000000"),
    ("路径 rest_size 极大",
     COOKIE + "00000001" + "000C0032FFFFFFFF" + "00010000"
     + "50544830FFFFFFFF" + "00000000"),
    ("路径分量个数极大",
     COOKIE + "00000001" + "000C0032FFFFFFFF" + "00010000"
     + "5054483000000004FFFFFFFF" + "00000000"),
    ("枚举项数远超记录长度",
     COOKIE + "00000001" + "0007001500FFFF" + "00010000" + "00000000"),
]

_MALFORMED_IDS = [item[0] for item in MALFORMED]


@pytest.mark.parametrize("name,blob_hex", MALFORMED, ids=_MALFORMED_IDS)
def test_malformed_blob_is_rejected(name, blob_hex):
    """人为构造的 blob 一律以 ValueError 拒绝，不抛其他异常。"""
    with pytest.raises(ValueError):
        V.parse_blob(bytes.fromhex(blob_hex))


@pytest.mark.parametrize("name,blob_hex", MALFORMED, ids=_MALFORMED_IDS)
def test_malformed_blob_is_rejected_by_decode(name, blob_hex):
    """解码入口同样拒绝，不产生部分结果。"""
    with pytest.raises(ValueError):
        V.decode_blob(bytes.fromhex(blob_hex))


@pytest.mark.parametrize("name,blob_hex", MALFORMED, ids=_MALFORMED_IDS)
def test_malformed_blob_size_is_rejected(name, blob_hex):
    """`blob_size` 与 `parse_blob` 对同一输入给出同样的拒绝。"""
    with pytest.raises(ValueError):
        V.blob_size(bytes.fromhex(blob_hex), 0)


def test_malformed_input_does_not_hang():
    """全部异常输入在有限时间内返回，声明的大计数不会变成长时间循环。"""
    started = time.monotonic()
    for _name, blob_hex in MALFORMED:
        with pytest.raises(ValueError):
            V.parse_blob(bytes.fromhex(blob_hex))
    assert time.monotonic() - started < 5.0


@pytest.mark.parametrize("sample", samples.SAMPLES, ids=lambda item: item["key"])
def test_every_truncation_is_rejected(sample):
    """把一个合法 blob 截断到任意长度，都必须被拒绝而不是读到界外。"""
    blob = sample["blob"]
    for length in range(1, len(blob)):
        with pytest.raises(ValueError):
            V.parse_blob(blob[:length])


@pytest.mark.parametrize("sample", samples.SAMPLES, ids=lambda item: item["key"])
def test_every_truncation_is_rejected_by_decode(sample):
    """截断后的 blob 在解码入口同样被拒绝。"""
    blob = sample["blob"]
    for length in range(1, len(blob)):
        with pytest.raises(ValueError):
            V.decode_blob(blob[:length])


def test_empty_input_is_rejected():
    """空输入被拒绝。"""
    for data in (b"", b"\x26", b"\x26\x00\x80"):
        with pytest.raises(ValueError):
            V.parse_blob(data)


def test_wrong_cookie_is_rejected():
    """cookie 不匹配被拒绝。"""
    with pytest.raises(ValueError):
        V.parse_blob(bytes.fromhex("00000000" + "00000001"))


def test_deeply_nested_variant_is_rejected(monkeypatch):
    """超过深度上限的嵌套 variant 被拒绝，不会递归到栈溢出。

    编码侧与解码侧共用同一上限，因此构造超限字节前先把上限临时放宽。
    """
    limit = V.bounds.MAX_NESTING
    monkeypatch.setattr(V.bounds, "MAX_NESTING", limit + 64)
    inner = V.build_blob(1, V.I32)
    for _ in range(limit + 32):
        inner = V.build_blob(inner, V.Variant)
    monkeypatch.setattr(V.bounds, "MAX_NESTING", limit)
    with pytest.raises(ArgumentFormatError):
        V.decode_blob(inner)


def test_encoder_refuses_depth_the_decoder_would_reject():
    """编码侧的嵌套上限与解码侧一致，不产出读不回来的数据区。"""
    node = V.I32
    value = 1
    for _ in range(V.bounds.MAX_NESTING + 2):
        node = V.cluster_of([("inner", node)], "Level")
        value = (value,)
    with pytest.raises(ArgumentFormatError):
        V.encode_data(node, value)
    with pytest.raises(ArgumentFormatError):
        V.build_blob(value, node)


def test_nesting_within_limit_is_accepted():
    """深度上限以内的嵌套 variant 正常解码。"""
    inner = V.build_blob(1, V.I32)
    for _ in range(4):
        inner = V.build_blob(inner, V.Variant)
    value, lvtype, _attributes = V.decode_blob(inner)
    assert lvtype.type_code == V.TYPE_VARIANT
    assert isinstance(value, (bytes, bytearray))


def test_trailing_bytes_are_ignored():
    """合法 blob 后面多出的字节不影响解析，`size` 只覆盖 blob 本身。"""
    sample = samples.BY_KEY["i32"]
    padded = sample["blob"] + b"\xFF" * 8
    value, _lvtype, _attributes = V.decode_blob(padded)
    assert value == 1
    assert V.blob_size(padded, 0) == len(sample["blob"])

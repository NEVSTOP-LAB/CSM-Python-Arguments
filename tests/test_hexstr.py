"""HEXSTR variant 参数编解码与 LabVIEW 实测样本的一致性测试。"""

import pytest

import labview_codec_samples as codec_samples
import labview_hexstr_samples as hexstr_samples
import labview_samples as samples
import labview_type_cases as type_cases
from csm.arguments import HexStr, protocol
from csm.arguments import datatypes as dt
from csm.arguments import lv_variant as V
from csm.arguments.errors import ArgumentFormatError

# 分组：HEXSTR（variant 内存映像的十六进制参数）
#   1. LabVIEW 产 → Python 解：probe_hexstr_encode.vi，基线 labview_hexstr_samples.py 的 ENCODE
#   2. Python 产 → LabVIEW 解：probe_hexstr_decode.vi，基线同上 的 DECODE
# 两个方向都按 types/labview_type_cases.py 里的 44 个数据类型参数化。

#: LabVIEW 2026 的 variant 不支持、因而无法经 HEXSTR 互操作的类型；
#: `DECODE` 里对应样本的 `error out` 记录了 VI 的报错，见 labview/MEASUREMENTS.md
LABVIEW_UNSUPPORTED = ("refnum", "enum_u64")

_BUILDERS = {
    "int32": lambda: V.I32.named("ki32"),
    "string": lambda: V.String.named("ks1"),
    "array{int32}": lambda: V.array_of(V.I32, 1, "kar"),
}

_HEXSTR_CASES = [(item[0], item[1], item[2], item[3]) for item in codec_samples.DATA_TO_HEXSTR]

#: 类型表里 AIXML 常量表达得了的键：两个方向都有实测样本
_EXPRESSIBLE = dict((item[0], (item[1], item[2])) for item in type_cases.CASES
                    if item[3] is not None)
#: 类型表全部键
_ALL = dict((item[0], (item[1], item[2])) for item in type_cases.CASES)


def _hexstr_id(item):
    return str(item[0])


def test_samples_cover_every_type_in_the_table():
    """两个方向的实测样本与类型表一一对应。"""
    assert set(hexstr_samples.ENCODE) == set(_EXPRESSIBLE)
    assert set(hexstr_samples.DECODE) == set(_ALL)


@pytest.mark.parametrize("key", sorted(_EXPRESSIBLE))
def test_encode_matches_labview_for_every_type(key):
    """LabVIEW 产出的 HEXSTR 与 Python 逐字节一致（`Convert Data to HexStr.vi`）。"""
    if key in LABVIEW_UNSUPPORTED:
        pytest.skip("LabVIEW 的 variant 不支持该类型，见 labview/MEASUREMENTS.md")
    lvtype, value = _EXPRESSIBLE[key]
    assert HexStr.convert_data_to_hexstr(value, lvtype) == hexstr_samples.ENCODE[key]


@pytest.mark.parametrize("key", sorted(_ALL))
def test_decode_matches_labview_for_every_type(key):
    """Python 写出的 HEXSTR 被 LabVIEW 解成同一段字节（`Convert HexStr to Data.vi`）。"""
    lvtype, value = _ALL[key]
    blob, error = hexstr_samples.DECODE[key]
    if key in LABVIEW_UNSUPPORTED:
        assert error[0], "预期 LabVIEW 报错"
        assert error[2].startswith("SubVI"), error[2]
        return
    assert error == (False, 0, "")
    assert HexStr.convert_data_to_hexstr(value, lvtype) == "<HEXSTR>" + blob


@pytest.mark.parametrize("key", sorted(LABVIEW_UNSUPPORTED))
def test_unsupported_types_still_round_trip_locally(key):
    """LabVIEW 不支持的类型在 Python 侧仍可往返。"""
    lvtype, value = _ALL[key]
    blob = HexStr.convert_data_to_hexstr(value, lvtype)
    decoded, decoded_type, _attributes = HexStr.convert_hexstr_to_data(blob, with_type=True)
    assert decoded == value
    assert decoded_type.type_code == lvtype.type_code


@pytest.mark.parametrize("value,type_name,label,expected", _HEXSTR_CASES)
def test_encode_matches_labview(value, type_name, label, expected):
    """编码结果与 `CSM - Convert Data to HexStr.vi` 一致。"""
    lvtype = _BUILDERS[type_name]()
    assert lvtype.name == label
    assert HexStr.convert_data_to_hexstr(value, lvtype) == expected


@pytest.mark.parametrize("value,type_name,label,expected", _HEXSTR_CASES)
def test_decode_labview_argument(value, type_name, label, expected):
    """解码 LabVIEW 输出的 HEXSTR 参数得到原值。"""
    assert HexStr.convert_hexstr_to_data(expected) == value


@pytest.mark.parametrize("sample", samples.SAMPLES, ids=lambda s: s["key"])
def test_decode_every_labview_sample(sample):
    """所有实测样本的 blob 都能解码并带回类型。"""
    value, lvtype, attributes = HexStr.convert_hexstr_to_data("<HEXSTR>" + sample["blob"].hex().upper(),
                                              with_type=True)
    assert value == sample["value"]
    assert lvtype.type_code == sample["lvtype"].type_code
    assert attributes == []


def test_decode_without_marker():
    """类型标记可以省略。"""
    argument = "<HEXSTR>2600800000000001000B400300046B69333200000100000000000100000000"
    assert HexStr.convert_hexstr_to_data(argument) == 1
    assert HexStr.convert_hexstr_to_data(argument[8:]) == 1


def test_marker_is_hexstr():
    """类型标记为 `<HEXSTR>`。"""
    assert protocol.argument_type(HexStr.convert_data_to_hexstr(1, V.I32)) == protocol.HEXSTR


def test_decode_rejects_bad_hex():
    """非法十六进制串被拒绝。"""
    with pytest.raises(ArgumentFormatError):
        HexStr.convert_hexstr_to_data("<HEXSTR>ZZZZ")


def test_decode_rejects_empty():
    """空内容被拒绝。"""
    with pytest.raises(ArgumentFormatError):
        HexStr.convert_hexstr_to_data("<HEXSTR>")


def test_decode_rejects_non_variant_bytes():
    """不是 variant blob 的字节被拒绝。"""
    with pytest.raises(ArgumentFormatError):
        HexStr.convert_hexstr_to_data("<HEXSTR>0011223344")


def test_waveform_round_trip():
    """波形经 HEXSTR 往返保持各分量。"""
    original = dt.LVWaveform(t0=dt.LVTimestamp(10, 0), dt=0.5, Y=[1.0, 2.0],
                             error=dt.LVError(True, -5, "bad"), attributes=dt.EMPTY_VARIANT_BLOB)
    argument = HexStr.convert_data_to_hexstr(original, V.waveform_of())
    decoded = HexStr.convert_hexstr_to_data(argument)
    assert decoded.t0 == original.t0
    assert decoded.dt == original.dt
    assert list(decoded.Y) == [1.0, 2.0]
    assert decoded.error == dt.LVError(True, -5, "bad")

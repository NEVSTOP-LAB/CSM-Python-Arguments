"""HEXSTR variant 参数编解码与 LabVIEW 实测样本的一致性测试。"""

import pytest

import labview_codec_samples as codec_samples
import labview_samples as samples
from csm.arguments import HexStr, protocol
from csm.arguments import datatypes as dt
from csm.arguments import variant as V
from csm.arguments.errors import ArgumentFormatError

_BUILDERS = {
    "int32": lambda: V.I32.named("ki32"),
    "string": lambda: V.String.named("ks1"),
    "array{int32}": lambda: V.array_of(V.I32, 1, "kar"),
}

_HEXSTR_CASES = [(item[0], item[1], item[2], item[3]) for item in codec_samples.DATA_TO_HEXSTR]


def _hexstr_id(item):
    return str(item[0])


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
    original = dt.Waveform(t0=dt.Timestamp(10, 0), dt=0.5, Y=[1.0, 2.0],
                           error=dt.Error(True, -5, "bad"), attributes=dt.EMPTY_VARIANT_BLOB)
    argument = HexStr.convert_data_to_hexstr(original, V.waveform_of())
    decoded = HexStr.convert_hexstr_to_data(argument)
    assert decoded.t0 == original.t0
    assert decoded.dt == original.dt
    assert list(decoded.Y) == [1.0, 2.0]
    assert decoded.error == dt.Error(True, -5, "bad")

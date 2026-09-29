"""ERRSTR 错误参数编解码与 LabVIEW 实测样本的一致性测试。"""

import pytest

import labview_codec_samples as samples
import labview_errstr_samples as errstr_samples
from csm.arguments import ErrorStr
from csm.arguments import datatypes as dt
from csm.arguments.errors import ArgumentFormatError

# 分组：ERRSTR（错误参数）
#   1. LabVIEW 产 → Python 解：probe_errstr.vi / probe_errstr_detail.vi /
#      probe_errstr_marker.vi / probe_errstr_ws*.vi / probe_errstr_bytes.vi，
#      基线 labview_errstr_samples.py
#   2. Python 产 → LabVIEW 解：probe_errstr_roundtrip.vi，基线同上
# 两个方向都按错误簇的字段（status / code / source 及其文本形态）参数化。


def _case_id(item):
    return "%s-%s" % (item[0][0], item[0][1])


@pytest.mark.parametrize("fields,expected", samples.ERROR_TO_ARGUMENT)
def test_encode_matches_labview(fields, expected):
    """编码结果与 `CSM - Convert Error to Argument.vi` 一致。"""
    assert ErrorStr.convert_error_to_argument(dt.LVError(*fields)) == expected


@pytest.mark.parametrize("fields,expected", errstr_samples.ERROR_TO_ARGUMENT)
def test_encode_matches_labview_detail(fields, expected):
    """编码结果与 `CSM - Convert Error to Argument.vi` 一致（含 code 边界与特殊描述）。"""
    assert ErrorStr.convert_error_to_argument(dt.LVError(*fields)) == expected


@pytest.mark.parametrize("argument,expected", errstr_samples.ARGUMENT_TO_ERROR)
def test_decode_matches_labview(argument, expected):
    """解码结果与 `CSM - Convert Argument to Error.vi` 一致。

    样本覆盖头部缺失、`Kind` 大小写与任意词、空格、`+` 号、代码越界饱和、
    标记为 `SAFESTR` / `HEXSTR` / 未知标记时的处理。
    """
    decoded = ErrorStr.convert_argument_to_error(argument)
    assert (decoded.status, decoded.code, decoded.source) == expected


@pytest.mark.parametrize("argument,expected", errstr_samples.ARGUMENT_TO_ERROR_BYTES)
def test_decode_matches_labview_bytes(argument, expected):
    """字节读回的样本解码结果与 LabVIEW 一致。"""
    decoded = ErrorStr.convert_argument_to_error(argument)
    assert (decoded.status, decoded.code, decoded.source) == expected


@pytest.mark.parametrize("fields,written,decoded", errstr_samples.ARGUMENT_FROM_PYTHON)
def test_python_output_is_parsed_by_labview(fields, written, decoded):
    """Python 写出的错误参数被 LabVIEW 解析出的错误簇与 Python 一致。

    `written` 是 Python 编码器的输出，`decoded` 是 LabVIEW 的实测结果；
    `code` 不为 0 时该结果就是原错误簇。
    """
    assert ErrorStr.convert_error_to_argument(dt.LVError(*fields)) == written
    parsed = ErrorStr.convert_argument_to_error(written)
    assert (parsed.status, parsed.code, parsed.source) == decoded
    if fields[1] != 0:
        assert decoded == fields


def test_encode_accepts_dict_and_sequence():
    """接受 dict 与序列形式描述错误簇。"""
    assert ErrorStr.convert_error_to_argument({"status": True, "code": -1, "source": "plain"}) == \
        "<ErrStr>[Error: -1]plain"
    assert ErrorStr.convert_error_to_argument([False, 1, "warn"]) == "<ErrStr>[Warning: 1]warn"
    assert ErrorStr.convert_error_to_argument(None) == ""


@pytest.mark.parametrize("fields,argument",
                         [item for item in samples.ERROR_TO_ARGUMENT if item[1]],
                         )
def test_decode_round_trip(fields, argument):
    """解码 LabVIEW 输出的错误参数得到原错误簇。"""
    decoded = ErrorStr.convert_argument_to_error(argument)
    assert (decoded.status, decoded.code, decoded.source) == fields


def test_decode_empty_is_no_error():
    """空串解码为无错误。"""
    assert ErrorStr.convert_argument_to_error("") == dt.LVError(False, 0, "")
    assert ErrorStr.convert_argument_to_error("   ") == dt.LVError(False, 0, "")


def test_decode_without_marker():
    """类型标记可以省略。"""
    assert ErrorStr.convert_argument_to_error("[Error: -1]plain") == dt.LVError(True, -1, "plain")


def test_decode_is_case_insensitive_on_marker():
    """类型标记比较不区分大小写。"""
    assert ErrorStr.convert_argument_to_error("<ERRSTR>[Warning: 2]w") == dt.LVError(False, 2, "w")


def test_decode_keeps_unparsable_text_as_source():
    """头部不是 `[Kind: code]` 时整段文本作为 source，不报错。"""
    assert ErrorStr.convert_argument_to_error("<HEXSTR>[Error: 1]x") == \
        dt.LVError(True, 0, "<HEXSTR>[Error: 1]x")
    assert ErrorStr.convert_argument_to_error("plain text") == dt.LVError(True, 0, "plain text")
    assert ErrorStr.convert_argument_to_error("<ErrStr>xx[Error: 5]y") == \
        dt.LVError(True, 0, "xx[Error: 5]y")


def test_encode_decode_round_trip_special_source():
    """含关键字、`%` 与换行的描述可往返。"""
    for source in ["", "plain", "a,b;c", "100%", "line1\r\nline2", "中文描述"]:
        original = dt.LVError(True, -42, source)
        assert ErrorStr.convert_argument_to_error(ErrorStr.convert_error_to_argument(original)) == original


@pytest.mark.parametrize("code", [-2147483649, 2147483648, 2 ** 40])
def test_encode_rejects_code_outside_i32(code):
    """错误码超出 I32 时被拒绝，编码成功即可解码。"""
    with pytest.raises(ArgumentFormatError):
        ErrorStr.convert_error_to_argument(dt.LVError(True, code, "x"))


@pytest.mark.parametrize("code", [-2147483648, 2147483647])
def test_encode_accepts_code_bounds(code):
    """I32 边界内的错误码可编码并解码。"""
    encoded = ErrorStr.convert_error_to_argument(dt.LVError(True, code, "x"))
    assert ErrorStr.convert_argument_to_error(encoded) == dt.LVError(True, code, "x")

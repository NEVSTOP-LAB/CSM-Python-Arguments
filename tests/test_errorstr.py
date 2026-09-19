"""ERRSTR 错误参数编解码与 LabVIEW 实测样本的一致性测试。"""

import pytest

import labview_codec_samples as samples
from csm.arguments import ErrorStr
from csm.arguments import datatypes as dt
from csm.arguments.errors import ArgumentFormatError


def _case_id(item):
    return "%s-%s" % (item[0][0], item[0][1])


@pytest.mark.parametrize("fields,expected", samples.ERROR_TO_ARGUMENT)
def test_encode_matches_labview(fields, expected):
    """编码结果与 `CSM - Convert Error to Argument.vi` 一致。"""
    assert ErrorStr.convert_error_to_argument(dt.Error(*fields)) == expected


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
    assert ErrorStr.convert_argument_to_error("") == dt.Error(False, 0, "")
    assert ErrorStr.convert_argument_to_error("   ") == dt.Error(False, 0, "")


def test_decode_without_marker():
    """类型标记可以省略。"""
    assert ErrorStr.convert_argument_to_error("[Error: -1]plain") == dt.Error(True, -1, "plain")


def test_decode_is_case_insensitive_on_marker():
    """类型标记比较不区分大小写。"""
    assert ErrorStr.convert_argument_to_error("<ERRSTR>[Warning: 2]w") == dt.Error(False, 2, "w")


def test_decode_rejects_other_marker():
    """其他类型标记被拒绝。"""
    with pytest.raises(ArgumentFormatError):
        ErrorStr.convert_argument_to_error("<HEXSTR>[Error: 1]x")


def test_decode_rejects_malformed():
    """缺少 `[Error: code]` 前缀时被拒绝。"""
    with pytest.raises(ArgumentFormatError):
        ErrorStr.convert_argument_to_error("<ErrStr>no-code-here")


def test_encode_decode_round_trip_special_source():
    """含关键字、`%` 与换行的描述可往返。"""
    for source in ["", "plain", "a,b;c", "100%", "line1\r\nline2", "中文描述"]:
        original = dt.Error(True, -42, source)
        assert ErrorStr.convert_argument_to_error(ErrorStr.convert_error_to_argument(original)) == original

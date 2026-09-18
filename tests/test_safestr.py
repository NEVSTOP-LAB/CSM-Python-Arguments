"""SAFESTR 安全字符串编解码与 LabVIEW 实测样本的一致性测试。"""

import pytest

import labview_codec_samples as samples
from csm.arguments import SafeStr, protocol
from csm.arguments.protocol import (
    _is_argument_type,
    _split_argument_type,
    _with_argument_type,
)


def test_keywords_match_labview():
    """关键字表与 `CSM - Keywords.vi` 的输出一致。"""
    assert list(SafeStr.KEYWORDS) == samples.KEYWORDS


def test_keywords_percent_matches_labview():
    """关键字的 %Hex 形式与 `CSM - Keywords.vi` 的输出一致。"""
    assert [SafeStr.KEYWORDS_PERCENT[word] for word in SafeStr.KEYWORDS] == samples.KEYWORDS_PERCENT


@pytest.mark.parametrize("text,ignore,expected", samples.MAKE_STRING_ARGUMENTS_SAFE)
def test_make_safe_matches_labview(text, ignore, expected):
    """编码结果与 `CSM - Make String Arguments Safe.vi` 一致。"""
    assert SafeStr.make_string_arguments_safe(text, ignore) == expected


@pytest.mark.parametrize("text,force,expected", samples.REVERT_ARGUMENTS_SAFE_STRING)
def test_revert_matches_labview(text, force, expected):
    """还原结果与 `CSM - Revert Arguments-Safe String.vi` 一致。"""
    assert SafeStr.revert_arguments_safe_string(text, force) == expected


@pytest.mark.parametrize("argument,expected", samples.ARGUMENT_TYPES)
def test_argument_type_matches_labview(argument, expected):
    """类型标记提取与 `CSM - Argument Type.vi` 一致。"""
    assert protocol.argument_type(argument) == expected


def test_type_marker_round_trip():
    """`<标记>` 前缀可原样拆出并拼回。"""
    marker, body = _split_argument_type("<SafeStr>a%2Cb")
    assert (marker, body) == ("SafeStr", "a%2Cb")
    assert _with_argument_type(marker, body) == "<SafeStr>a%2Cb"


def test_marker_comparison_is_case_insensitive():
    """类型标记比较不区分大小写。"""
    assert _is_argument_type("<SAFESTR>a", protocol.SAFESTR)
    assert _is_argument_type("<SafeStr>a", protocol.SAFESTR)
    assert not _is_argument_type("a", protocol.SAFESTR)


def test_make_safe_then_revert_round_trip():
    """带关键字、`%`、空串与多字节字符的字符串可往返。"""
    for text in ["", "abc", "a,b;c", "100%41", "%2C", "a->|b", "中文,测试", "a\tb\r\nc"]:
        safe = SafeStr.make_string_arguments_safe(text)
        assert SafeStr.revert_arguments_safe_string(safe, force_convert=True) == text


def test_make_safe_without_marker_still_reverts_with_force():
    """未加标记的安全串在 force 模式下仍可还原。"""
    safe = SafeStr.make_string_arguments_safe("a,b", ignore_argument_type=True)
    assert safe == "a%2Cb"
    assert SafeStr.revert_arguments_safe_string(safe, force_convert=True) == "a,b"


def test_unicode_percent_repair():
    """`%XX` 序列按 UTF-8 还原。"""
    safe = SafeStr.make_string_arguments_safe("中%文")
    assert "%25" in safe
    assert SafeStr.revert_arguments_safe_string(safe, force_convert=True) == "中%文"


def test_literal_percent_is_escaped():
    """裸 `%` 转义为 `%25`，且不触发类型标记。"""
    assert SafeStr.make_string_arguments_safe("100%") == "100%25"
    assert SafeStr.make_string_arguments_safe("100%", ignore_argument_type=True) == "100%25"

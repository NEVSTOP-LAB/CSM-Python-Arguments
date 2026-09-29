"""SAFESTR 安全字符串编解码与 LabVIEW 实测样本的一致性测试。"""

import pytest

import labview_codec_samples as samples
import labview_safestr_samples as safestr_samples
from csm.arguments import SafeStr, protocol
from csm.arguments.protocol import (
    _is_argument_type,
    _split_argument_type,
    _with_argument_type,
)

# 分组：SAFESTR（安全字符串参数）
#   1. LabVIEW 产 → Python 解：probe_safestr.vi / probe_safestr_detail.vi /
#      probe_safestr_bytes.vi，基线 labview_safestr_samples.py
#   2. Python 产 → LabVIEW 解：probe_safestr_roundtrip.vi，基线同上
# 两个方向都按数据类型的文本形态（String / Path / Tag / Refnum）参数化。


def test_keywords_match_labview():
    """关键字表与 `CSM - Keywords.vi` 的输出一致。"""
    assert list(SafeStr.KEYWORDS) == samples.KEYWORDS


def test_keywords_percent_matches_labview():
    """关键字的 %Hex 形式与 `CSM - Keywords.vi` 的输出一致。"""
    assert [SafeStr.KEYWORDS_PERCENT[word] for word in SafeStr.KEYWORDS] == samples.KEYWORDS_PERCENT


@pytest.mark.parametrize("text,ignore,expected",
                         safestr_samples.MAKE_STRING_ARGUMENTS_SAFE)
def test_make_safe_matches_labview(text, ignore, expected):
    """String / Path / Tag / Refnum 文本的编码结果与 LabVIEW 一致。

    样本覆盖关键字各形态、`%`、回车换行与制表符、路径、Tag、VISA / IVI 资源名、
    非 ASCII 文本，以及 `Ignore Argument Type` 两个取值。
    """
    assert SafeStr.make_string_arguments_safe(text, ignore) == expected


@pytest.mark.parametrize("text,force,expected", safestr_samples.REVERT_ARGUMENTS_SAFE_STRING)
def test_revert_matches_labview(text, force, expected):
    """还原结果与 `CSM - Revert Arguments-Safe String.vi` 一致。"""
    assert SafeStr.revert_arguments_safe_string(text, force) == expected


@pytest.mark.parametrize("text,expected", safestr_samples.REVERT_BYTES)
def test_revert_bytes_match_labview(text, expected):
    """换行与制表符样本的还原结果与 LabVIEW 逐字节一致。"""
    assert SafeStr.revert_arguments_safe_string(text) == expected


@pytest.mark.parametrize("text,ignore,written,origin", safestr_samples.REVERT_FROM_PYTHON)
def test_python_output_is_restored_by_labview(text, ignore, written, origin):
    """Python 写出的安全串被 LabVIEW 还原回原文本。

    `written` 是 Python 编码器的输出，探针把 `force_convert` 置 True 交给
    `CSM - Revert Arguments-Safe String.vi`；`origin` 是 LabVIEW 的实测结果。
    """
    assert SafeStr.make_string_arguments_safe(text, ignore) == written
    assert SafeStr.revert_arguments_safe_string(written, force_convert=True) == origin
    if not text.upper().startswith("<SAFESTR>"):
        assert origin == text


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


def test_revert_only_restores_the_keyword_table():
    """还原只换回关键字表的 `%Hex` 与 `%25`，不做逐字节百分号解码。"""
    for text in ["%41", "%7E", "a%20b", "%80", "%C3%A9", "%E4%B8%AD", "%2c", "%00",
                 "a%5Cb"]:
        assert SafeStr.revert_arguments_safe_string("<SAFESTR>" + text, False) == text
    assert SafeStr.revert_arguments_safe_string("<SAFESTR>%252C", False) == "%2C"
    assert SafeStr.revert_arguments_safe_string("<SAFESTR>%25%41", False) == "%%41"


def test_revert_marker_rules():
    """标记只在开头、不区分大小写；无标记且不强制转换时原样返回。"""
    assert SafeStr.revert_arguments_safe_string("<SAFESTR><SAFESTR>abc") == "<SAFESTR>abc"
    assert SafeStr.revert_arguments_safe_string("<SafeStr>abc<SafeStr>") == "abc<SafeStr>"
    assert SafeStr.revert_arguments_safe_string(" <SAFESTR>%2C") == " <SAFESTR>%2C"
    assert SafeStr.revert_arguments_safe_string("<HEXSTR>2600") == "<HEXSTR>2600"


def test_unicode_percent_repair():
    """非 ASCII 不被转义，`%` 的转义可还原。"""
    safe = SafeStr.make_string_arguments_safe("中%文")
    assert "%25" in safe
    assert SafeStr.revert_arguments_safe_string(safe, force_convert=True) == "中%文"


def test_literal_percent_is_escaped():
    """裸 `%` 转义为 `%25`，且不触发类型标记。"""
    assert SafeStr.make_string_arguments_safe("100%") == "100%25"
    assert SafeStr.make_string_arguments_safe("100%", ignore_argument_type=True) == "100%25"

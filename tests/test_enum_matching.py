"""Enum 匹配顺序：完整匹配先于正则匹配（LabVIEW 实测）。

探针 `labview/interop/_backup/probe_enum_match.vi` 用标签含正则元字符的枚举
`uint8{A[B],Autumn,Run(1),C++,Plan Z}` 送入七种文本，实测结论：

- `A[B]`、`Run(1)`、`C++` 命中与文本**字面相同**的标签，尽管它们作为正则分别失配、
  匹配 `Run1`、根本非法；
- `[CP]lan Z` 没有同名字面标签，按正则命中 `Plan Z`；
- `aut` 没有同名字面标签，按正则或子串命中 `Autumn`；
- 纯数字按序号解析。

本文件同时校验实测 blob 能被解码为同样的下标，以及 Python 侧匹配顺序与实测一致。
"""

import pytest

from csm.arguments.api_string import enum as enum_codec
from csm.arguments.errors import ArgumentFormatError
from csm.arguments.lv_variant import blob as blob_codec

from labview_api_string_samples import ENUM_MATCH_BLOBS, ENUM_MATCH_CASES, ENUM_MATCH_ITEMS


@pytest.mark.parametrize("text,index", ENUM_MATCH_CASES)
def test_measured_blob_decodes_to_expected_index(text, index):
    """LabVIEW 输出的 blob 解码为实测下标，标签顺序一致。"""
    blob = dict(ENUM_MATCH_BLOBS)[text]
    value, lvtype, _attributes = blob_codec.decode_blob(bytes.fromhex(blob))
    assert list(lvtype.items) == ENUM_MATCH_ITEMS
    assert value == index


@pytest.mark.parametrize("text,index", ENUM_MATCH_CASES)
def test_matching_order_agrees_with_labview(text, index):
    """Python 侧的匹配顺序与实测一致。"""
    assert enum_codec.api_string_to_data(text, ENUM_MATCH_ITEMS) == index


@pytest.mark.parametrize("text", ["A[B]", "Run(1)", "C++"])
def test_exact_label_wins_over_regex(text):
    """文本与某个标签字面相同即命中该标签，不按正则解释文本。"""
    assert enum_codec.api_string_to_data(text, ENUM_MATCH_ITEMS) == ENUM_MATCH_ITEMS.index(text)


def test_exact_match_is_case_insensitive():
    """完整匹配不区分大小写。"""
    assert enum_codec.api_string_to_data("autumn", ["A[B]", "Autumn"]) == 1


def test_regex_still_matches_when_no_label_is_literal():
    """没有同名字面标签时仍按正则匹配。"""
    assert enum_codec.api_string_to_data("[CP]lan Z", ENUM_MATCH_ITEMS) == 4


def test_invalid_regex_falls_back_to_substring():
    """模式非法时退化为子串匹配。"""
    assert enum_codec.api_string_to_data("C++", ["AXB", "C++"]) == 1
    assert enum_codec.api_string_to_data("(unclosed", ["x(unclosedy"]) == 0


def test_unmatched_text_is_rejected_without_warnings():
    """未匹配的文本被拒绝，且不向外传播 re 的警告。"""
    import warnings

    with warnings.catch_warnings():
        warnings.simplefilter("error")
        with pytest.raises(ArgumentFormatError):
            enum_codec.api_string_to_data("zzz", ENUM_MATCH_ITEMS)
        with pytest.raises(ArgumentFormatError):
            enum_codec.api_string_to_data("a&&b", ENUM_MATCH_ITEMS)

"""LabVIEW 与 Python 在线互检的判定逻辑测试。

不依赖 LabVIEW：用实测基线里的 LabVIEW 侧数据（编码文本、解码 blob）驱动
`labview/interop/spec/py_harness.py` 的判定函数，检查两侧数据的一致性结论。
"""

import os
import sys

import pytest

_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(_ROOT, "labview", "interop", "spec"))

import labview_api_string_samples as api_samples        # noqa: E402
import labview_errstr_samples as errstr_samples         # noqa: E402
import labview_hexstr_samples as hexstr_samples         # noqa: E402
import labview_safestr_samples as safestr_samples       # noqa: E402
import py_harness as harness                            # noqa: E402
from csm.arguments import lv_variant                       # noqa: E402

# 分组：打包方式 × 方向
#   方向 A：LabVIEW 数据 + 编码函数 → Python 解码 → 与声明的 Python 侧数据比对
#   方向 B：Python 数据 + 编码函数 → LabVIEW 解码 → 与声明的 LabVIEW 侧数据比对
# 每个用例单独判定，判定文案由 `labview/interop/spec/py_harness.py` 给出。

_ERRSTR_TYPE = lv_variant.cluster_of([("status", lv_variant.Boolean), ("code", lv_variant.I32),
                                   ("source", lv_variant.String)])


def _case_ids(packing, cases):
    return ["%s-%s" % (packing, key) for key in sorted(cases)]


def _labview_text(packing, key, case):
    """LabVIEW 侧编码出的文本，取实测基线。"""
    if packing == "safestr":
        return case.packed
    if packing == "errstr":
        fields = (case.datum.status, case.datum.code, case.datum.source)
        for item_fields, text in errstr_samples.ERROR_TO_ARGUMENT:
            if item_fields == fields:
                return text
        raise KeyError(key)
    if packing == "hexstr":
        return hexstr_samples.ENCODE[key[len("hex_"):]]
    return api_samples.ENCODE[key[len("api_"):]][0]


def _labview_blob(packing, key, case):
    """LabVIEW 侧解码出的 variant blob，优先取实测值。"""
    if case.labview_blob is not None:
        return bytes.fromhex(case.labview_blob)
    if packing == "safestr":
        return lv_variant.build_blob(case.after_labview, lv_variant.String)
    return lv_variant.build_blob(case.after_labview, _ERRSTR_TYPE)


def _expected(case, verdict, divergences):
    if verdict == "PASS":
        return
    reason = divergences.get((case.packing, case.key))
    assert reason, "%s 判定为 %s，但没有登记差异" % (case.key, verdict)
    assert verdict.startswith("DIVERGE"), verdict


@pytest.mark.parametrize("packing,key", [("safestr", k) for k in sorted(harness.direction_a_cases("safestr"))]
                         + [("errstr", k) for k in sorted(harness.direction_a_cases("errstr"))]
                         + [("hexstr", k) for k in sorted(harness.direction_a_cases("hexstr"))]
                         + [("api", k) for k in sorted(harness.direction_a_cases("api"))])
def test_labview_encoded_text_is_decoded_by_python(packing, key):
    """方向 A：LabVIEW 实测编码文本经 Python 解码后的结论与登记一致。"""
    case = harness.direction_a_cases(packing)[key]
    verdict = harness.check_decode(packing, key, _labview_text(packing, key, case))
    _expected(case, verdict, harness.ENCODE_DIVERGENCES)


@pytest.mark.parametrize("packing,key", [("safestr", k) for k in sorted(harness.direction_b_cases("safestr"))]
                         + [("errstr", k) for k in sorted(harness.direction_b_cases("errstr"))]
                         + [("hexstr", k) for k in sorted(harness.direction_b_cases("hexstr"))]
                         + [("api", k) for k in sorted(harness.direction_b_cases("api"))])
def test_labview_decoded_blob_matches_declared_data(packing, key):
    """方向 B：Python 编码文本经 LabVIEW 实测解码后的结论与登记一致。"""
    case = harness.direction_b_cases(packing)[key]
    verdict = harness.check_labview_decode(packing, key, _labview_blob(packing, key, case))
    _expected(case, verdict, harness.DECODE_DIVERGENCES)


@pytest.mark.parametrize("packing,count", [("safestr", 26), ("errstr", 22), ("hexstr", 35), ("api", 35)])
def test_direction_a_covers_declared_cases(packing, count):
    """方向 A 的用例数与规格声明一致。"""
    assert len(harness.direction_a_cases(packing)) == count


@pytest.mark.parametrize("packing,count", [("safestr", 26), ("errstr", 22), ("hexstr", 43), ("api", 34)])
def test_direction_b_covers_declared_cases(packing, count):
    """方向 B 的用例数与规格声明一致。"""
    assert len(harness.direction_b_cases(packing)) == count


@pytest.mark.parametrize("packing,key", [("safestr", "safe_comma"), ("errstr", "err_plain"),
                                        ("hexstr", "hex_i32"), ("api", "api_i32")])
def test_corrupted_labview_text_is_reported(packing, key):
    """被改动的 LabVIEW 文本必须判定为不一致。"""
    case = harness.direction_a_cases(packing)[key]
    assert harness.check_decode(packing, key, _labview_text(packing, key, case) + "x").startswith("FAIL")


@pytest.mark.parametrize("packing,key", [("safestr", "py_safe_plain"), ("errstr", "py_err_plain"),
                                        ("hexstr", "py_hex_i32"), ("api", "py_api_i32")])
def test_corrupted_labview_blob_is_reported(packing, key):
    """被改动的 LabVIEW 解码产物必须判定为不一致。"""
    case = harness.direction_b_cases(packing)[key]
    blob = bytearray(_labview_blob(packing, key, case))
    blob[-1] ^= 0xFF
    assert harness.check_labview_decode(packing, key, bytes(blob)).startswith("FAIL")


def test_python_encoder_output_is_the_declared_text():
    """方向 B 交给 LabVIEW 的文本等于用例声明的编码结果。"""
    for packing in ("safestr", "errstr", "hexstr", "api"):
        for key in harness.direction_b_cases(packing):
            assert harness.encode(packing, key) == harness.direction_b_cases(packing)[key].packed

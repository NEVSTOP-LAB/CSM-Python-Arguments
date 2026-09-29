#!/usr/bin/env python
"""生成「Python 产 → LabVIEW 解」与「LabVIEW 产 → Python 解」的探针规格。

输入常量取 Python 侧编解码器的输出：

- SAFESTR：`SafeStr.make_string_arguments_safe` 的结果交给
  `CSM - Revert Arguments-Safe String.vi`（`Force Convert` 取 True）。
- ERRSTR：`ErrorStr.convert_error_to_argument` 的结果交给
  `CSM - Convert Argument to Error.vi`。
- HEXSTR：两个方向共用 `tests/labview_variant_cases.py` 的类型表，解码方向把
  `HexStr.convert_data_to_hexstr` 的结果交给 `CSM - Convert HexStr to Data.vi`。

SAFESTR / ERRSTR 的输入清单读 `labview/specs/` 下手工维护的编码侧规格，
保证与「LabVIEW 产」方向的样本是同一批。

用法：python labview/gen_roundtrip_specs.py <out-dir>
"""

import json
import os
import re
import sys

_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(_ROOT, "src"))
sys.path.insert(0, os.path.join(_ROOT, "tests"))

from csm.arguments import ErrorStr, HexStr, SafeStr, api                   # noqa: E402
from csm.arguments.datatypes import Error                            # noqa: E402
import labview_api_cases as api_cases                                # noqa: E402
import labview_variant_cases as variant_cases                        # noqa: E402

SPECS = os.path.join(_ROOT, "labview", "specs")
REVERT_TARGET = "Communicable State Machine.lvlib:CSM - Revert Arguments-Safe String.vi"
ERROR_TARGET = "Communicable State Machine.lvlib:CSM - Convert Argument to Error.vi"
TO_HEXSTR_TARGET = "Communicable State Machine.lvlib:CSM - Convert Data to HexStr.vi"
FROM_HEXSTR_TARGET = "Communicable State Machine.lvlib:CSM - Convert HexStr to Data.vi"
TO_API_TARGET = "API String Arguments Support.lvlib:Data To API String Arguments.vi"
FROM_API_TARGET = ("API String Arguments Support.lvlib:"
                   "Convert API String Arguments to Data(variant).vi")

_ESCAPE = re.compile(r"\\([0-9A-Fa-f]{2}|.)")


def lv_text(text):
    """把 LabVIEW 字面量里的 `\\XX` 转义换成真实字符。"""
    def repl(match):
        item = match.group(1)
        if len(item) == 2 and all(char in "0123456789abcdefABCDEF" for char in item):
            return chr(int(item, 16))
        return {"t": "\t", "n": "\n", "r": "\r", "s": " ", "\\": "\\"}.get(item, item)
    return _ESCAPE.sub(repl, text)


def load(name):
    with open(os.path.join(SPECS, name), "r", encoding="utf-8") as handle:
        return json.load(handle)


def const_text(case, index=0):
    item = case["constants"][index]
    return lv_text(item["value"]) if item.get("literal") else item["value"]


def cluster_fields(case):
    item = case["constants"][0]
    parts = item["value"].strip("[]").split(",")
    if len(parts) <= 2:
        return parts[0] == "true", int(parts[1]), ""
    source = lv_text(parts[2]) if item.get("literal") else parts[2]
    return parts[0] == "true", int(parts[1]), source


def safestr_cases():
    cases = []
    for case in load("safestr_types.json")["cases"]:
        if not case["key"].startswith("safe_"):
            continue
        text = const_text(case)
        ignore = case["constants"][1]["value"] == "true"
        cases.append({
            "key": "py_safe_%s" % case["key"][len("safe_"):],
            "target": REVERT_TARGET,
            "constants": [
                {"name": "Safe Argument String", "type": "string",
                 "value": SafeStr.make_string_arguments_safe(text, ignore)},
                {"name": "Force Convert (F)", "type": "bool", "value": "true"},
            ],
            "outputs": [{"name": "Origin Argument String", "type": "string", "flatten": True}],
        })
    return cases


def errstr_cases():
    cases = []
    for case in load("errstr_types.json")["cases"]:
        if not case["key"].startswith("err_"):
            continue
        status, code, source = cluster_fields(case)
        argument = ErrorStr.convert_error_to_argument(Error(status, code, source))
        cases.append({
            "key": "py_err_%s" % case["key"][len("err_"):],
            "target": ERROR_TARGET,
            "constants": [{"name": "Argument", "type": "string", "value": argument}],
            "outputs": [{"name": "Error", "type": "cluster{bool.status,int32.code,string.source}",
                         "raw": True, "flatten": True}],
        })
    return cases


def hexstr_encode_cases():
    """LabVIEW 产：常量转 variant 后交给 `Convert Data to HexStr.vi`。"""
    cases = []
    for key, _lvtype, _value, lv_type, lv_value in variant_cases.CASES:
        if lv_type is None:
            continue
        cases.append({
            "key": "hex_%s" % key,
            "target": TO_HEXSTR_TARGET,
            "constants": [{"name": "Variant", "type": lv_type, "value": lv_value,
                           "toVariant": True}],
            "outputs": [{"name": "HEX String (0-9,A-F)", "type": "string"}],
        })
    return cases


def hexstr_decode_cases():
    """Python 产：`HexStr.convert_data_to_hexstr` 的结果交给 `Convert HexStr to Data.vi`。"""
    cases = []
    for key, lvtype, value, _lv_type, _lv_value in variant_cases.CASES:
        cases.append({
            "key": "py_hex_%s" % key,
            "target": FROM_HEXSTR_TARGET,
            "constants": [{"name": "HEX String", "type": "string",
                           "value": HexStr.convert_data_to_hexstr(value, lvtype)}],
            "outputs": [
                {"name": "Variant", "type": "variant", "raw": True, "flatten": True},
                {"name": "error out", "type": "cluster{bool.status,int32.code,string.source}",
                 "raw": True, "flatten": True},
            ],
        })
    return cases


def api_encode_cases():
    """LabVIEW 产：各类型的常量交给 `Data To API String Arguments.vi`。"""
    cases = []
    for key, _lvtype, _value, lv_type, lv_value in variant_cases.CASES:
        if lv_type is None:
            continue
        cases.append({
            "key": "api_%s" % key,
            "target": TO_API_TARGET,
            "constants": [{"name": "data", "type": lv_type, "value": lv_value,
                           "toVariant": True}],
            "outputs": [
                {"name": "String", "type": "string"},
                {"name": "error", "type": "cluster{bool.status,int32.code,string.source}",
                 "raw": True, "flatten": True},
            ],
        })
    return cases


def api_format_cases():
    """LabVIEW 产：上游演示的文本形式交给 `Convert API String Arguments to Data(variant).vi`。"""
    cases = []
    for item in api_cases.CASES:
        if item.lv_type is None:
            continue
        cases.append({
            "key": "fmt_%s" % item.key,
            "target": FROM_API_TARGET,
            "constants": [
                {"name": "String", "type": "string", "value": item.text},
                {"name": "Type", "type": item.lv_type, "value": item.lv_value,
                 "toVariant": True},
            ],
            "outputs": [
                {"name": "Data", "type": "variant", "raw": True, "flatten": True},
                {"name": "error", "type": "cluster{bool.status,int32.code,string.source}",
                 "raw": True, "flatten": True},
            ],
        })
    return cases


def api_roundtrip_cases():
    """Python 产：`api.convert_data_to_api_string_arguments` 的结果交给 LabVIEW 解析。"""
    cases = []
    for key, lvtype, value, lv_type, lv_value in variant_cases.CASES:
        if lv_type is None:
            continue
        cases.append({
            "key": "py_api_%s" % key,
            "target": FROM_API_TARGET,
            "constants": [
                {"name": "String", "type": "string",
                 "value": api.convert_data_to_api_string_arguments(value, lvtype)},
                {"name": "Type", "type": lv_type, "value": lv_value, "toVariant": True},
            ],
            "outputs": [
                {"name": "Data", "type": "variant", "raw": True, "flatten": True},
                {"name": "error", "type": "cluster{bool.status,int32.code,string.source}",
                 "raw": True, "flatten": True},
            ],
        })
    return cases


SPEC_FILES = (
    ("roundtrip_safestr_errstr.json",
     "Python 产 → LabVIEW 解：Python 编码器的输出交给 CSM VI 解析",
     lambda: safestr_cases() + errstr_cases()),
    ("hexstr_encode.json",
     "LabVIEW 产 → Python 解：各类型的常量经 Convert Data to HexStr 输出 HEXSTR",
     hexstr_encode_cases),
    ("hexstr_decode.json",
     "Python 产 → LabVIEW 解：Python 写出的 HEXSTR 交给 Convert HexStr to Data 解析",
     hexstr_decode_cases),
    ("api_encode.json",
     "LabVIEW 产 → Python 解：各类型的常量经 Data To API String Arguments 输出文本",
     api_encode_cases),
    ("api_formats.json",
     "LabVIEW 产 → Python 解：上游演示的文本形式交给 Convert API String Arguments to Data",
     api_format_cases),
    ("api_roundtrip.json",
     "Python 产 → LabVIEW 解：Python 写出的 API String 交给 Convert API String Arguments to Data",
     api_roundtrip_cases),
)


def main(argv):
    out_dir = argv[1] if len(argv) > 1 else SPECS
    for name, description, build in SPEC_FILES:
        spec = {"description": description, "cases": build()}
        path = os.path.join(out_dir, name)
        with open(path, "w", encoding="utf-8") as handle:
            json.dump(spec, handle, ensure_ascii=False, indent=2)
            handle.write("\n")
        print("wrote %s (%d cases)" % (path, len(spec["cases"])))


if __name__ == "__main__":
    main(sys.argv)

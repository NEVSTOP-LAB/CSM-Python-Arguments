#!/usr/bin/env python
"""生成「Python 产 → LabVIEW 解」的探针规格。

输入常量取 Python 侧编码器的输出：SAFESTR 取 `SafeStr.make_string_arguments_safe`
的结果交给 `CSM - Revert Arguments-Safe String.vi`，ERRSTR 取
`ErrorStr.convert_error_to_argument` 的结果交给 `CSM - Convert Argument to Error.vi`。
输入清单直接读 `labview/specs/` 下的编码侧规格，保证两个方向用同一批样本。

用法：python labview/gen_roundtrip_specs.py <out.json>
"""

import json
import os
import re
import sys

_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(_ROOT, "src"))

from csm.arguments import ErrorStr, SafeStr                      # noqa: E402
from csm.arguments.datatypes import Error                        # noqa: E402

SPECS = os.path.join(_ROOT, "labview", "specs")
REVERT_TARGET = "Communicable State Machine.lvlib:CSM - Revert Arguments-Safe String.vi"
ERROR_TARGET = "Communicable State Machine.lvlib:CSM - Convert Argument to Error.vi"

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


def main(argv):
    out = argv[1] if len(argv) > 1 else os.path.join(SPECS, "roundtrip_safestr_errstr.json")
    spec = {
        "description": "Python 产 → LabVIEW 解：Python 编码器的输出交给 CSM VI 解析",
        "cases": safestr_cases() + errstr_cases(),
    }
    with open(out, "w", encoding="utf-8") as handle:
        json.dump(spec, handle, ensure_ascii=False, indent=2)
        handle.write("\n")
    print("wrote %s (%d cases)" % (out, len(spec["cases"])))


if __name__ == "__main__":
    main(sys.argv)

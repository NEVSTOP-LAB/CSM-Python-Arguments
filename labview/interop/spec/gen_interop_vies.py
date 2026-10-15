#!/usr/bin/env python
"""按已有规格生成两张在线互检 VI 的 AIXML。

每个用例一个独立数据块，共用一条链路：

- 方向 A（`interop_labview_to_python.vi`）：LabVIEW 常量 → 打包方式的编码 VI →
  文本经 `System Exec.vi` 交给同目录的 `py_harness.py check-decode` 判定。
- 方向 B（`interop_python_to_labview.vi`）：`System Exec.vi` 调
  `py_harness.py encode` 取 Python 写出的文本 → LabVIEW 的解码 VI →
  `Flatten To String` → 交回 `check-labview-decode` 判定。

用例与常量取自 `labview/specs/` 的规格（与实测基线同一批），每个用例的判定结果
单独落在 `<打包方式> <用例键>` 指示器上。

用法：python labview/interop/spec/gen_interop_vies.py <out-dir> [<python-exe>]
"""

import json
import os
import sys

_HERE = os.path.dirname(os.path.abspath(__file__))
_LABVIEW = os.path.dirname(os.path.dirname(_HERE))
_ROOT = os.path.dirname(_LABVIEW)
sys.path.insert(0, _LABVIEW)

from gen_call_probe import (Emitter, ORD_NAME, ORD_TYPE, _escape,   # noqa: E402
                            _escape_term, _escape_value)

SPECS = os.path.join(_ROOT, "labview", "specs")
HARNESS = os.path.join(_HERE, "py_harness.py")

#: 方向 → ((打包方式, 规格文件, 用例键前缀), ...)
DIRECTIONS = {
    "a": (("safestr", "safestr_types.json", "safe_"),
          ("errstr", "errstr_types.json", "err_"),
          ("hexstr", "hexstr_encode.json", "hex_"),
          ("api", "api_encode.json", "api_")),
    "b": (("safestr", "safestr_roundtrip.json", "py_safe_"),
          ("errstr", "errstr_roundtrip.json", "py_err_"),
          ("hexstr", "hexstr_decode.json", "py_hex_"),
          ("api", "api_roundtrip.json", "py_api_")),
}

ACTIONS = {"a": "check-decode", "b": "check-labview-decode"}


def load(name):
    with open(os.path.join(SPECS, name), "r", encoding="utf-8") as handle:
        return json.load(handle)["cases"]


def command(python_exe, action, packing, key):
    return '"%s" "%s" %s %s %s' % (python_exe, HARNESS, action, packing, key)


def constants(out, case, skip_first=False):
    """按规格发出用例常量，返回 `(名称, 线名)` 列表。"""
    nets = []
    for index, item in enumerate(case.get("constants", ())):
        if skip_first and index == 0:
            continue
        net = "%s.in%d" % (case["key"], index)
        out.constant(net, item.get("type", "string"), item.get("value", ""),
                     item.get("label", ""), item.get("literal", False))
        if item.get("toVariant"):
            variant = "%s.var%d" % (case["key"], index)
            out.node("To Variant", "anything:%s" % net, "Variant:%s" % variant)
            net = variant
        nets.append((item["name"], net))
    return nets


def emit_interop(out, case, packing, action, python_exe):
    """发出规格里的数据块，并把结果交给 Python 判定。"""
    key = case["key"]
    sources = case.get("constants", ())
    skip_first = action != "check-decode"
    nets = constants(out, case, skip_first=skip_first)
    text = "%s.text" % key
    if action == "check-decode":
        out.call(case["target"],
                 ",".join("%s:%s" % (_escape_term(name), net) for name, net in nets),
                 "%s:%s" % (_escape_term(case["outputs"][0]["name"]), text))
    else:
        out.constant("%s.cmd" % key, "string", command(python_exe, "encode", packing, key))
        out.call("System Exec.vi",
                 "command line:%s.cmd" % key,
                 "standard output:%s" % text)
        inputs = [(sources[0]["name"], text)] + nets
        out.call(case["target"],
                 ",".join("%s:%s" % (_escape_term(name), net) for name, net in inputs),
                 "%s:%s" % (_escape_term(case["outputs"][0]["name"]), "%s.raw" % key))
        source = "%s.raw" % key
        if case["outputs"][0].get("type") != "variant":
            out.node("To Variant", "anything:%s" % source, "Variant:%s.var" % key)
            source = "%s.var" % key
        out.node("Flatten To String",
                 "anything:%s,%s:ord0.c" % (source, ORD_NAME),
                 "data string:%s.flat" % key)
        text = "%s.flat" % key
    out.constant("%s.judge" % key, "string", command(python_exe, action, packing, key))
    out.call("System Exec.vi",
             "command line:%s.judge,standard input:%s" % (key, text),
             "standard output:%s.result" % key)
    out.indicator("%s %s" % (packing, key), "string", "%s.result" % key, value="")


def build(direction, python_exe):
    out = Emitter("interop_%s" % direction, "LabVIEW 与 Python 在线互检（方向 %s）"
                  % direction.upper())
    out.constant("ord0.c", ORD_TYPE, "0")
    count = 0
    for packing, name, prefix in DIRECTIONS[direction]:
        for case in load(name):
            if not case["key"].startswith(prefix):
                continue
            emit_interop(out, case, packing, ACTIONS[direction], python_exe)
            count += 1
    return out.finish(), count


def main(argv):
    out_dir = argv[1]
    python_exe = argv[2] if len(argv) > 2 else sys.executable
    for direction in ("a", "b"):
        xml, count = build(direction, python_exe)
        path = os.path.join(out_dir, "interop_%s.xml" % direction)
        with open(path, "w", encoding="utf-8") as handle:
            handle.write(xml)
        print("wrote %s (%d cases)" % (path, count))


if __name__ == "__main__":
    main(sys.argv)

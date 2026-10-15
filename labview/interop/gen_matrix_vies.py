#!/usr/bin/env python
"""按「方案 × 数据类型」生成在线互检用例 VI 的 AIXML。

每个用例一个 VI，落在 `labview/interop/<方案>/<数据类型>.vi`，同一个 VI 里接两个方向：

- 方向 A（LabVIEW 编码 → Python 解码）：LabVIEW 常量经本方案的编码 VI 得到参数字符串，
  交给 `py.Check CSM Argument.vi`；Python 用本仓库代码解码并与声明数据比对，判定文案写到
  `<临时目录>/csm_interop_<方案>.<用例>.verdict.txt`，VI 读回该文件与 `PASS` 比对。
- 方向 B（Python 编码 → LabVIEW 解码）：`py.Generate CSM Argument.vi` 让 Python 编出参数字符串
  并写到 `<临时目录>/csm_interop_<方案>.<用例>.text.txt`；LabVIEW 读回后经解码 VI 解出数据，
  再用编码 VI 编回文本，与 Python 写出的文本逐字符比对。

生成的 VI `Call` 只认内存里已加载的 VI，仓库里的两个子 VI 默认不在内存（报 `Error 53 Unsupported SubVI`），
因此两个子 VI 用 `Open VI Reference`（路径常量）+ `Ctrl Val.Set` + `Run VI` + `Close Reference` 按路径调用。

用例声明与两侧数据取自 `labview/specs/*.json`（与规格驱动互检同一批），每个用例的判定逻辑
在 `labview/interop/check.py`。

用法：python labview/interop/gen_matrix_vies.py <out-dir> [<方案> ...]
"""

import json
import os
import sys

_HERE = os.path.dirname(os.path.abspath(__file__))
_LABVIEW = os.path.dirname(_HERE)
_ROOT = os.path.dirname(_LABVIEW)
_SPECS = os.path.join(_LABVIEW, "specs")

if _HERE not in sys.path:
    sys.path.insert(0, _HERE)

import check                                                             # noqa: E402

#: 方案 → 接线声明
#:
#: - `dir_a` / `dir_b`：`(规格文件, 用例键前缀)`；方向 A 的常量取自 A 规格，方向 B 的取自 B 规格。
#: - `compare`：方向 B 的比较方式。`const` 比解码结果与方向 A 规格第一个常量；
#:   `reencode` 比「解码后再编回」的文本与 Python 写出的文本。
#: - `encode` / `decode` / `reencode`：`(目标, 输入项, 输出端子名, error 端子名或 None)`。
#:   带 error 端子的 `Call` 才走 `error in (no error)` / `error out` 链条。
#: - 输入项取值来源：
#:   `("aconst", N)` 方向 A 规格第 N 个常量（`toVariant` 已过 `To Variant`）；
#:   `("bconst", N)` 方向 B 规格第 N 个常量；`text` Python 写出的文本；`decoded` 解码 VI 的输出。
METHODS = {
    "safestr": {
        "dir_a": ("safestr_types.json", "safe_"),
        "dir_b": ("safestr_roundtrip.json", "py_safe_"),
        "compare": "const",
        "encode": ("Communicable State Machine.lvlib:CSM - Make String Arguments Safe.vi",
                   [("Argument String", ("aconst", 0)), ("Ignore Argument Type(F)", ("aconst", 1))],
                   "Safe Argument String", None),
        "decode": ("Communicable State Machine.lvlib:CSM - Revert Arguments-Safe String.vi",
                   [("Safe Argument String", "text"), ("Force Convert (F)", ("bconst", 1))],
                   "Origin Argument String", None),
        "reencode": ("Communicable State Machine.lvlib:CSM - Make String Arguments Safe.vi",
                     [("Argument String", "decoded"), ("Ignore Argument Type(F)", ("aconst", 1))],
                     "Safe Argument String", None),
    },
    "errstr": {
        "dir_a": ("errstr_types.json", "err_"),
        "dir_b": ("errstr_roundtrip.json", "py_err_"),
        "compare": "reencode",
        "encode": ("Communicable State Machine.lvlib:CSM - Convert Error to Argument.vi",
                   [("Error", ("aconst", 0))],
                   "Argument", None),
        "decode": ("Communicable State Machine.lvlib:CSM - Convert Argument to Error.vi",
                   [("Argument", "text")],
                   "Error", None),
        "reencode": ("Communicable State Machine.lvlib:CSM - Convert Error to Argument.vi",
                     [("Error", "decoded")],
                     "Argument", None),
    },
    "hexstr": {
        "dir_a": ("hexstr_encode.json", "hex_"),
        "dir_b": ("hexstr_decode.json", "py_hex_"),
        "compare": "const",
        "encode": ("Communicable State Machine.lvlib:CSM - Convert Data to HexStr.vi",
                   [("Variant", ("aconst", 0))],
                   "HEX String (0-9,A-F)", None),
        "decode": ("Communicable State Machine.lvlib:CSM - Convert HexStr to Data.vi",
                   [("HEX String", "text")],
                   "Variant", "error out"),
        "reencode": ("Communicable State Machine.lvlib:CSM - Convert Data to HexStr.vi",
                     [("Variant", "decoded")],
                     "HEX String (0-9,A-F)", None),
    },
    "api": {
        "dir_a": ("api_encode.json", "api_"),
        "dir_b": ("api_roundtrip.json", "py_api_"),
        "compare": "reencode",
        "encode": ("API String Arguments Support.lvlib:Data To API String Arguments.vi",
                   [("data", ("aconst", 0))],
                   "String", "error out"),
        "decode": ("API String Arguments Support.lvlib:Convert API String Arguments to Data(variant).vi",
                   [("String", "text"), ("Type", ("bconst", 1))],
                   "Data", "error"),
        "reencode": ("API String Arguments Support.lvlib:Data To API String Arguments.vi",
                     [("data", "decoded")],
                     "String", "error out"),
    },
}

#: 子 VI 的绝对路径：按路径打开引用调用（`Call` 只认已载入内存的 VI）
SUBVI_CHECK = os.path.join(_LABVIEW, "tempate", "py.Check CSM Argument.vi")
SUBVI_GEN = os.path.join(_LABVIEW, "tempate", "py.Generate CSM Argument.vi")

#: 方案 → 用例 VI 所在子文件夹名（与 `check.py` 的 packing 名一致，api 用命名空间名）
FOLDERS = {"safestr": "safestr", "errstr": "errstr", "hexstr": "hexstr", "api": "api_string"}

ERROR_TYPE = "cluster{bool.status,int32.code,string.source}"
ERROR_DEFAULT = "[false,0,]"
VERDICT_PASS = "PASS"

#: 内嵌进 VI 的 Python 代码：只做 import 与转发，具体判定在 `check.py`
PYCODE = '''import sys

sys.path.insert(0, r"%(root)s")

from labview.interop import check


def RunCheck(argument):
    return check.run_check(%(method)r, %(key_a)r, argument)


def RunEncode():
    return check.run_encode(%(method)r, %(key_b)r)
'''


def _escape(value):
    """XML 属性转义。"""
    return (value.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
            .replace('"', "&quot;"))


def _escape_value(value):
    """普通字符串值：反斜杠双写，换行写成 LabVIEW 的 `\\0A`。

    规格里标了 `literal` 的常量走 `_escape`：值本身就是 LabVIEW 的转义写法，反斜杠不双写。
    """
    text = value.replace("\r\n", "\n").replace("\n", "\x00NL\x00")
    text = text.replace("\\", "\\\\")
    text = text.replace("\x00NL\x00", "\\0A")
    return _escape(text)


def _term(name):
    """端子名里的 `:` 与 `,` 是 AIXML 的分隔符，需转义。"""
    return name.replace(":", "\\3A").replace(",", "\\2C")


#: 生成的 lvlib 的 LVVersion，与 `labview/labview.lvproj` 一致
LVLIB_VERSION = "26008000"


def lvlib_xml(folder, suffixes):
    """一个编码方案的 lvlib：把该文件夹下的用例 VI 全部收成成员。

    四个方案的用例 VI 里有大量同名文件（`i32.vi` 等在 HEXSTR 与 API String 下都出现），
    各自进一个 lvlib 后限定名不同（`hexstr.lvlib:i32.vi` 对 `api_string.lvlib:i32.vi`），
    同时打开不会报重名冲突。

    成员 URL 相对 lvlib 文件本身（LabVIEW 的写法是 `../<文件名>`，即 lvlib 所在文件夹）。
    """
    lines = ["<?xml version='1.0' encoding='UTF-8'?>", '  <Library LVVersion="%s">' % LVLIB_VERSION]
    for suffix in sorted(suffixes):
        name = "%s.vi" % suffix
        lines.append('    <Item Name="%s" Type="VI" URL="../%s"/>' % (name, name))
    lines.append("  </Library>")
    return "\n".join(lines) + "\n"


def write_lvlibs(root):
    """写出四个方案的 lvlib，返回写出的文件路径列表。"""
    grouped = {}
    for case in cases():
        grouped.setdefault(case.folder, []).append(case.suffix)
    paths = []
    for folder, suffixes in sorted(grouped.items()):
        directory = os.path.join(root, folder)
        os.makedirs(directory, exist_ok=True)
        path = os.path.join(directory, "%s.lvlib" % folder)
        with open(path, "w", encoding="utf-8") as handle:
            handle.write(lvlib_xml(folder, suffixes))
        paths.append(path)
    return paths


def _spec(name):
    with open(os.path.join(_SPECS, name), "r", encoding="utf-8") as handle:
        return json.load(handle)["cases"]


def _by_key(name, key):
    for item in _spec(name):
        if item["key"] == key:
            return item
    return None


class Case(object):
    """一个用例：方案 + 数据类型 + 两个方向各自的规格键。"""

    __slots__ = ("method", "suffix", "key_a", "key_b", "case_a", "case_b")

    def __init__(self, method, suffix, case_a, case_b):
        self.method = method
        self.suffix = suffix
        self.case_a = case_a
        self.case_b = case_b
        self.key_a = case_a["key"] if case_a else None
        self.key_b = case_b["key"] if case_b else None

    @property
    def directions(self):
        return (("a", self.key_a) if self.key_a else ("b", self.key_b) if self.key_b else None)

    @property
    def folder(self):
        """用例 VI 所在子文件夹名。"""
        return FOLDERS[self.method]


def cases(only=None):
    """全部用例：方向 A 与方向 B 规格的用例键合并（去掉 `py_` 前缀后对齐）。"""
    result = []
    for method, spec in sorted(METHODS.items()):
        if only and method not in only:
            continue
        file_a, prefix_a = spec["dir_a"]
        file_b, prefix_b = spec["dir_b"]
        suffix_a = dict((item["key"][len(prefix_a):], item) for item in _spec(file_a)
                        if item["key"].startswith(prefix_a))
        suffix_b = dict((item["key"][len(prefix_b):], item) for item in _spec(file_b)
                        if item["key"].startswith(prefix_b))
        for suffix in sorted(set(suffix_a) | set(suffix_b)):
            result.append(Case(method, suffix, suffix_a.get(suffix), suffix_b.get(suffix)))
    return result


class Emitter(object):
    """一个用例 VI 的 AIXML。"""

    def __init__(self, name, description):
        self.lines = ['<VI _name="%s" description="%s">' % (_escape(name), _escape(description))]
        self.uid = 4000
        self.consts = []
        self.body = []

    def next_uid(self):
        self.uid += 1
        return self.uid

    # ── 元素 ────────────────────────────────────────────────────────────────
    def constant(self, net, typ, value, name="", literal=False):
        self.consts.append((net, typ, value, name, literal))
        return net

    def node(self, name, inputs, outputs, extra=""):
        parts = ['_name="%s"' % name]
        if inputs:
            parts.append('inputs="%s"' % inputs)
        if outputs:
            parts.append('outputs="%s"' % outputs)
        self.body.append('  <Node %s%s uid="%d" uid_parent="root"/>'
                         % (" ".join(parts), extra, self.next_uid()))

    def invoke(self, method, inputs, outputs):
        self.body.append('  <Node _name="Invoke Node" target="%s" type="{LV.VI}" inputs="%s"'
                         ' outputs="%s" uid="%d" uid_parent="root"/>'
                         % (method, inputs, outputs, self.next_uid()))

    def call(self, target, inputs, outputs):
        self.body.append('  <Call target="%s" inputs="%s" outputs="%s" uid="%d" uid_parent="root"/>'
                         % (_escape(target), inputs, outputs, self.next_uid()))

    def indicator(self, name, typ, net, value="[]"):
        self.body.append('  <Indicator _name="%s" inputs="value:%s" type="%s" uid="%d"'
                         ' uid_parent="root" value="%s"/>'
                         % (_escape(name), net, typ, self.next_uid(), _escape(value)))

    def free_label(self, text):
        self.body.append('  <FreeLabel comment="%s" uid="%d" uid_parent="root"/>'
                         % (_escape(text), self.next_uid()))

    def render(self):
        out = [self.lines[0]]
        for net, typ, value, name, literal in self.consts:
            label = ' _name="%s"' % _escape(name) if name else ""
            text = _escape(value) if literal else _escape_value(value)
            out.append('  <Constant%s outputs="value:%s" type="%s" uid="%d" uid_parent="root"'
                       ' value="%s"/>' % (label, net, typ, self.next_uid(), text))
        out.extend(self.body)
        out.append("</VI>")
        return "\n".join(out) + "\n"

    # ── 公共线路 ────────────────────────────────────────────────────────────
    def wire_constants(self, case):
        """发出常量：子 VI 路径、内嵌 Python 代码、控件名、循环共用值。"""
        self.constant("subvi.check", "path", SUBVI_CHECK)
        self.constant("subvi.gen", "path", SUBVI_GEN)
        self.constant("pycode", "string", PYCODE % {
            "root": _ROOT, "method": case.method, "key_a": case.key_a or "", "key_b": case.key_b or ""},
            "python code")
        self.constant("fname.check", "string", "RunCheck", "function name")
        self.constant("fname.gen", "string", "RunEncode", "function name")
        self.constant("ctl.pycode", "string", "python code")
        self.constant("ctl.fname", "string", "function name")
        self.constant("ctl.arg", "string", "CSM Argument")
        self.constant("count", "int32", "-1")
        self.constant("wait", "bool", "true")
        self.constant("pass", "string", VERDICT_PASS)

    def wire_case_constants(self, side, case, nets):
        """发出方向 A / B 规格里的常量，登记到 `nets` 里。"""
        item = case.case_a if side == "a" else case.case_b
        for index, constant in enumerate(item.get("constants", ())):
            net = "%s.c%d" % (side, index)
            self.constant(net, constant.get("type", "string"), constant.get("value", ""),
                          literal=constant.get("literal", False))
            if constant.get("toVariant"):
                variant = "%s.v%d" % (side, index)
                self.node("To Variant", "anything:%s" % net, "Variant:%s" % variant)
                net = variant
            nets[side][index] = net

    def wire_decoded_input(self, spec, case, nets):
        """按声明把 `Call` 的输入项接到线名上。"""
        entries = []
        for terminal, source in spec:
            if source == "text":
                net = "py.text"
            elif source == "decoded":
                net = "b.decoded"
            elif isinstance(source, tuple):
                side, index = source[0][0], source[1]
                net = nets[side][index]
            else:
                raise ValueError(source)
            entries.append("%s:%s" % (_term(terminal), net))
        return entries

    def wire_call(self, role, call, case, nets, error_in, extra_inputs=()):
        """发出一个 `Call`：输出落在 `role` 线上，返回 `(输出线名, error 线名或 None)`。"""
        target, spec, output, error_terminal = call
        entries = self.wire_decoded_input(spec, case, nets)
        entries.extend(extra_inputs)
        if error_terminal:
            entries.append("error in (no error):%s" % error_in)
        outputs = "%s:%s" % (_term(output), role)
        err_net = None
        if error_terminal:
            err_net = "%s.err" % role
            outputs += ",%s:%s" % (_term(error_terminal), err_net)
        self.call(target, ",".join(entries), outputs)
        return role, err_net


def emit(case):
    """发出一个用例 VI 的 AIXML。"""
    method = case.method
    spec = METHODS[method]
    description = "%s / %s：LabVIEW ↔ Python 双向互检" % (case.folder, case.suffix)
    out = Emitter("%s.%s.vi" % (case.folder, case.suffix), description)
    out.wire_constants(case)
    out.node("Temporary Directory", "", "path:tmpdir")
    nets = {"a": {}, "b": {}}
    if case.case_a:
        out.wire_case_constants("a", case, nets)
    if case.case_b:
        out.wire_case_constants("b", case, nets)

    if case.case_a:
        out.free_label("方向 A：LabVIEW 编码 → Python 解码")
        text, _ = out.wire_call("a.text", spec["encode"], case, nets, "")
        # 按路径调用 py.Check CSM Argument.vi：写入 python code / function name / CSM Argument
        out.node("Open VI Reference", "vi path:subvi.check", "vi reference:check.ref,error out:a.e1")
        out.invoke("Ctrl Val.Set", "reference:check.ref,error in (no error):a.e1,Control Name:ctl.pycode,"
                                   "Value:pycode", "reference out:,error out:a.e2")
        out.invoke("Ctrl Val.Set", "reference:check.ref,error in (no error):a.e2,Control Name:ctl.fname,"
                                   "Value:fname.check", "reference out:,error out:a.e3")
        out.invoke("Ctrl Val.Set", "reference:check.ref,error in (no error):a.e3,Control Name:ctl.arg,"
                                   "Value:%s" % text, "reference out:,error out:a.e4")
        out.invoke("Run VI", "reference:check.ref,error in (no error):a.e4,Wait until done:wait,"
                             "Auto Dispose Ref:", "reference out:,error out:a.e5")
        out.node("Close Reference", "reference:check.ref,error in (no error):a.e5", "error out:a.e6")
        out.node("Build Path", "base path:tmpdir,name or relative path:%s" % out.constant(
            "verdict.name", "string", check.verdict_name(method, case.key_a)),
            "appended path:a.verdict.path")
        out.node("Read from Text File",
                 "file (use dialog):a.verdict.path,count:count,error in:a.e6,prompt (Open existing file):",
                 "refnum out:,text:a.verdict,cancelled:,error out:a.e7")
        out.node("Equal?", "x:a.verdict,y:pass", "x = y?:a.matched")
        out.indicator("lv2py", "bool", "a.matched", value="false")
        out.indicator("lv2py result", "string", "a.verdict", value="")
        out.indicator("lv2py error", ERROR_TYPE, "a.e7", value=ERROR_DEFAULT)

    if case.case_b:
        out.free_label("方向 B：Python 编码 → LabVIEW 解码")
        out.node("Open VI Reference", "vi path:subvi.gen", "vi reference:gen.ref,error out:b.e1")
        out.invoke("Ctrl Val.Set", "reference:gen.ref,error in (no error):b.e1,Control Name:ctl.pycode,"
                                   "Value:pycode", "reference out:,error out:b.e2")
        out.invoke("Ctrl Val.Set", "reference:gen.ref,error in (no error):b.e2,Control Name:ctl.fname,"
                                   "Value:fname.gen", "reference out:,error out:b.e3")
        out.invoke("Run VI", "reference:gen.ref,error in (no error):b.e3,Wait until done:wait,"
                             "Auto Dispose Ref:", "reference out:,error out:b.e4")
        out.node("Close Reference", "reference:gen.ref,error in (no error):b.e4", "error out:b.e5")
        out.node("Build Path", "base path:tmpdir,name or relative path:%s" % out.constant(
            "text.name", "string", check.text_name(method, case.key_b)),
            "appended path:b.text.path")
        out.node("Read from Text File",
                 "file (use dialog):b.text.path,count:count,error in:b.e5,prompt (Open existing file):",
                 "refnum out:,text:py.text,cancelled:,error out:b.e6")
        decoded, err = out.wire_call("b.decoded", spec["decode"], case, nets, "b.e6")
        mode = spec["compare"]
        if mode == "const" and case.case_a:
            # 解码结果直接与声明数据比对；LabVIEW 表达不了该类型的常量时退回「编回文本」
            out.node("Equal?", "x:%s,y:%s" % (decoded, nets["a"][0]), "x = y?:b.matched")
        else:
            reencoded, err = out.wire_call("b.reencoded", spec["reencode"], case, nets, err or "b.e6")
            out.node("Equal?", "x:%s,y:py.text" % reencoded, "x = y?:b.matched")
            out.indicator("py2lv reencoded", "string", reencoded, value="")
        out.indicator("py2lv", "bool", "b.matched", value="false")
        out.indicator("py2lv text", "string", "py.text", value="")
        out.indicator("py2lv error", ERROR_TYPE, err or "b.e6", value=ERROR_DEFAULT)

    return out.render()


def main(argv):
    out_dir = argv[1]
    only = argv[2:]
    os.makedirs(out_dir, exist_ok=True)
    manifest = []
    for case in cases(only):
        path = os.path.join(out_dir, "%s.%s.xml" % (case.folder, case.suffix))
        with open(path, "w", encoding="utf-8") as handle:
            handle.write(emit(case))
        manifest.append({"method": case.method, "folder": case.folder, "suffix": case.suffix,
                         "xml": path, "vi": os.path.join(_HERE, case.folder, "%s.vi" % case.suffix),
                         "key_a": case.key_a, "key_b": case.key_b})
    with open(os.path.join(out_dir, "manifest.json"), "w", encoding="utf-8") as handle:
        json.dump(manifest, handle, ensure_ascii=False, indent=1)
    print("wrote %d cases into %s" % (len(manifest), out_dir))


if __name__ == "__main__":
    main(sys.argv)

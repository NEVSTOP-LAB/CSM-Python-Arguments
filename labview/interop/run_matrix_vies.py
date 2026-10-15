#!/usr/bin/env python
"""驱动 LabVIEW 跑全部互检用例 VI，并汇总两个方向的判定。

流程：`gen_matrix_vies.py` 的用例表 → 确保两个桥子 VI 已装进 `user.lib`（用例 VI 要直接 `Call` 它们）
→ 逐个 `ValidateAIXML` → `ConvertAIXMLToVI` 生成到 `labview/interop/<方案>/<数据类型>.vi`
→ 读出指示器 → 汇总。

判定由 VI 给出（方向 A 是桥子 VI的 `matched`），本脚本只比对「实际」与「登记」：

- 方向 A（`lv2py`）预期为真，除非该用例在 `spec/py_harness.py` 的 `ENCODE_DIVERGENCES` 里。
- 方向 B（`py2lv`）预期为真，除非该用例在 `ENCODE_DIVERGENCES` 或 `DECODE_DIVERGENCES` 里。

结果分类：`PASS` 与登记一致、`DIVERGE` 命中登记的发散、`FAIL` 该通过却没通过、
`CONVERGED` 登记的发散已不再复现。

用法：python labview/interop/run_matrix_vies.py [--exe <LabVIEWMCP.exe>] [--only <方案> ...]
       [--suffix <数据类型>] [--skip-generate]
"""

import argparse
import json
import locale
import os
import subprocess
import sys
import threading
import time

_HERE = os.path.dirname(os.path.abspath(__file__))
_LABVIEW = os.path.dirname(_HERE)
_ROOT = os.path.dirname(_LABVIEW)

if _HERE not in sys.path:
    sys.path.insert(0, _HERE)

import bridge_install                                                  # noqa: E402
import check                                                             # noqa: E402
import gen_matrix_vies as gen                                            # noqa: E402
import py_harness as harness                                             # noqa: E402

DEFAULT_EXE = os.environ.get("LABVIEW_MCP_EXE", r"C:\Tools\labview-mcp\bin\LabVIEWMCP.exe")

#: 用例键前缀，去掉后即数据类型名；与 `gen_matrix_vies.py` 的前缀一致
_PREFIXES = ("py_safe_", "py_err_", "py_hex_", "py_api_", "safe_", "err_", "hex_", "api_")

#: 只在「按数据类型拆分的互检」里才看得到的差异：`(文件夹, 用例名, 方向) -> 原因`。
#: 这些不是本仓库的缺陷，而是 LabVIEW 侧编解码的行为，登记后该用例按 `DIVERGE` 计。
MATRIX_DIVERGENCES = {
    # LabVIEW 的 API String 解码重建簇类型：字段名变成类型名，取值一致
    ("api_string", "cluster", "b"):
        "LabVIEW 的 API String 解码把簇字段名换成类型名（Numeric / Boolean / Origin Argument String），"
        "再编回文本与 Python 写出的不同；取值一致，字段名只在 LabVIEW 侧丢掉",
    ("api_string", "error", "b"):
        "同上：错误簇的字段名被换成类型名，取值一致",
    ("api_string", "error_ok", "b"):
        "同上：错误簇的字段名被换成类型名，取值一致",
    ("api_string", "array_cluster", "b"):
        "同上：数组元素簇的字段名被换成类型名，取值一致",
    ("api_string", "array_cluster_2d", "b"):
        "同上：二维数组元素簇的字段名被换成类型名，取值一致",
    ("api_string", "cluster_nested", "b"):
        "同上：嵌套簇的字段名被换成类型名，取值一致",
    ("api_string", "cluster_array2d", "b"):
        "同上：簇内数组的字段名被换成类型名，取值一致",
    # 空变体在 LabVIEW 侧编回十六进制时丢内容
    ("hexstr", "null", "b"):
        "LabVIEW 解出空变体后再编回十六进制得到空串，Python 写出的空变体 blob 无法从 LabVIEW 侧复现",
}


def suffix_of(key):
    for prefix in _PREFIXES:
        if key.startswith(prefix):
            return key[len(prefix):]
    return key


def expected_failures():
    """返回 `({(文件夹, 用例名): 原因}, {(文件夹, 用例名): 原因})`，分别对应两个方向的预期发散。"""
    def collect(table):
        return dict(((gen.FOLDERS[packing], suffix_of(key)), reason)
                    for (packing, key), reason in table.items())

    a_fail = collect(harness.ENCODE_DIVERGENCES)
    b_fail = collect(harness.DECODE_DIVERGENCES)
    b_fail.update(a_fail)
    for (folder, suffix, side), reason in MATRIX_DIVERGENCES.items():
        if side == "a":
            a_fail[(folder, suffix)] = reason
            b_fail.setdefault((folder, suffix), reason)
        else:
            b_fail[(folder, suffix)] = reason
    return a_fail, b_fail


class Server(object):
    """常驻的 labview-mcp 会话（stdio JSON-RPC）。"""

    def __init__(self, exe):
        self.proc = subprocess.Popen([exe], stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                                     stderr=subprocess.PIPE, bufsize=0)
        self._cond = threading.Condition()
        self._responses = {}
        self._id = 0
        threading.Thread(target=self._drain, args=(self.proc.stderr,), daemon=True).start()
        threading.Thread(target=self._read, daemon=True).start()
        self.call("initialize", {"protocolVersion": "2025-06-18", "capabilities": {},
                                 "clientInfo": {"name": "interop-matrix", "version": "1.0"}})
        self.notify("notifications/initialized", {})

    @staticmethod
    def _drain(stream):
        for _ in iter(stream.readline, b""):
            pass

    def _read(self):
        for line in iter(self.proc.stdout.readline, b""):
            text = line.decode("utf-8", "replace").strip()
            if not text.startswith("{"):
                continue
            try:
                message = json.loads(text)
            except ValueError:
                continue
            if "id" in message:
                with self._cond:
                    self._responses[message["id"]] = message
                    self._cond.notify_all()

    def _send(self, payload):
        self.proc.stdin.write((json.dumps(payload) + "\n").encode("utf-8"))
        self.proc.stdin.flush()

    def notify(self, method, params):
        self._send({"jsonrpc": "2.0", "method": method, "params": params})

    def call(self, method, params, timeout=900):
        with self._cond:
            self._id += 1
            request_id = self._id
        self._send({"jsonrpc": "2.0", "id": request_id, "method": method, "params": params})
        with self._cond:
            while request_id not in self._responses:
                if not self._cond.wait(timeout):
                    raise RuntimeError("%s 超时" % method)
            return self._responses.pop(request_id)

    def tool(self, name, args):
        """调用工具并把返回文本解析成 JSON（工具返回的是 JSON 字符串）。"""
        message = self.call("tools/call", {"name": name, "arguments": args})
        result = message.get("result", {})
        text = "".join(item.get("text", "") for item in result.get("content", ()))
        try:
            return json.loads(text)
        except ValueError:
            return {"raw": text, "isError": result.get("isError")}


def _prepare(case):
    """运行前把两个中间文件写成哨兵：VI 不会读到上一轮的判定，也不会读不存在的文件。"""
    for key, path in ((case.key_a, check.verdict_path(case.method, case.key_a or "")),
                      (case.key_b, check.text_path(case.method, case.key_b or ""))):
        if not key:
            continue
        with open(path, "w", newline="") as handle:
            handle.write("PENDING")


def _verdict_text(case):
    """方向 A 的判定原因：`check.py` 写的判定文件（VI 不读它，汇总时带出来供排查）。

    `check.py` 在 LabVIEW 的 Python 里按本机代码页写这个文件，所以先试 UTF-8、失败再按本机代码页解。
    """
    if not case.key_a:
        return ""
    try:
        with open(check.verdict_path(case.method, case.key_a), "rb") as handle:
            raw = handle.read()
    except OSError:
        return ""
    for encoding in ("utf-8", locale.getpreferredencoding(False)):
        try:
            text = raw.decode(encoding).strip()
            break
        except (UnicodeDecodeError, LookupError):
            continue
    else:
        text = raw.decode("utf-8", "replace").strip()
    return "" if text == "PENDING" else text


def _fail(stage, payload):
    """把工具级错误（如端口失联）连同 `errorKind` 一起报出来。"""
    reason = payload.get("errorMessage") or payload.get("error") or payload.get("raw", "")
    kind = payload.get("errorKind")
    return {"ok": False, "stage": stage, "message": ("[%s] %s" % (kind, reason)) if kind
            else reason}


def run_case(server, case, xml_dir, skip_generate):
    """生成并运行一个用例 VI，返回原始结果。"""
    xml_path = os.path.join(xml_dir, "%s.%s.xml" % (case.folder, case.suffix))
    with open(xml_path, "w", encoding="utf-8") as handle:
        handle.write(gen.emit(case))
    vi_dir = os.path.join(_HERE, case.folder)
    vi_path = os.path.join(vi_dir, "%s.vi" % case.suffix)
    os.makedirs(vi_dir, exist_ok=True)
    reused = False

    if not skip_generate:
        verdict = server.tool("lvai_validate_aixml", {"aiXmlFilePath": xml_path})
        if verdict.get("errorCode"):
            return _fail("validate", verdict)
        made = server.tool("lvai_convert_aixml_to_vi",
                           {"aiXmlFilePath": xml_path, "viPath": vi_path})
        if made.get("errorCode"):
            if "1357" not in str(made.get("errorMessage", "")):
                return _fail("generate", made)
            # 1357：同名 VI 已在内存里，磁盘上还是上一版的框图——记下来，别当成已重新生成
            reused = True
    _prepare(case)
    values = server.tool("lvai_run_vi_and_read_values",
                         {"viPath": vi_path, "timeoutSeconds": 300})
    items = values.get("values") or {}
    if not items:
        failure = _fail("run", values)
        if "Could not find a port" in failure["message"]:
            # LabVIEW 被弹窗卡住或服务刚重启：等一下再试一次
            time.sleep(15)
            _prepare(case)
            values = server.tool("lvai_run_vi_and_read_values",
                                 {"viPath": vi_path, "timeoutSeconds": 300})
            items = values.get("values") or {}
            if not items:
                return _fail("run", values)
        if not items:
            return failure
    return {"ok": True, "reused": reused,
            "values": dict((name, item.get("value")) for name, item in items.items())}


def judge(expect_pass, got):
    if got == expect_pass:
        return "PASS" if expect_pass else "DIVERGE"
    return "FAIL" if expect_pass else "CONVERGED"


def _expected(failures, folder, suffix):
    return (folder, suffix) not in failures


def main(argv=None):
    parser = argparse.ArgumentParser()
    parser.add_argument("--exe", default=DEFAULT_EXE)
    parser.add_argument("--only", nargs="*", default=None)
    parser.add_argument("--suffix", nargs="*", default=None)
    parser.add_argument("--skip-generate", action="store_true")
    parser.add_argument("--xml-dir", default=os.path.join(_ROOT, ".tmp", "matrix-xml"))
    parser.add_argument("--out", default=os.path.join(_ROOT, ".tmp", "matrix-results.json"))
    options = parser.parse_args(argv)

    os.makedirs(options.xml_dir, exist_ok=True)
    os.makedirs(os.path.dirname(os.path.abspath(options.out)), exist_ok=True)
    a_fail, b_fail = expected_failures()
    wanted = set(options.suffix) if options.suffix else None
    todo = [case for case in gen.cases(options.only)
            if wanted is None or case.suffix in wanted]
    print("用例 %d 个，开始驱动 LabVIEW" % len(todo), flush=True)
    try:
        installed = bridge_install.ensure_installed()
    except RuntimeError as error:
        print(str(error), flush=True)
        return 1
    print("桥子 VI 已就绪：%s" % installed, flush=True)
    libraries = gen.write_lvlibs(_HERE)
    print("已同步 lvlib：%s" % ", ".join(sorted(os.path.basename(path) for path in libraries)),
          flush=True)
    server = Server(options.exe)
    results = []
    try:
        for index, case in enumerate(todo, start=1):
            outcome = run_case(server, case, options.xml_dir, options.skip_generate)
            record = {"method": case.method, "folder": case.folder, "suffix": case.suffix,
                      "key_a": case.key_a, "key_b": case.key_b}
            if outcome.get("reused"):
                record["reused"] = True
            if not outcome["ok"]:
                record["verdicts"] = dict((side, "FAIL") for side, key in
                                          (("a", case.key_a), ("b", case.key_b)) if key)
                record["stage"] = outcome["stage"]
                record["message"] = outcome["message"]
            else:
                values = outcome["values"]
                verdicts = {}
                if case.key_a:
                    verdicts["a"] = judge(_expected(a_fail, case.folder, case.suffix),
                                          values.get("lv2py") == "1")
                if case.key_b:
                    verdicts["b"] = judge(_expected(b_fail, case.folder, case.suffix),
                                          values.get("py2lv") == "1")
                record["verdicts"] = verdicts
                reason = _verdict_text(case)
                if reason:
                    record["verdict"] = reason
                for name, value in sorted(values.items()):
                    if isinstance(value, str) and value:
                        record[name] = value
            results.append(record)
            with open(options.out, "w", encoding="utf-8") as handle:
                json.dump(results, handle, ensure_ascii=False, indent=1)
            print("[%3d/%3d] %-10s %-20s A=%-10s B=%-10s %s" % (
                index, len(todo), case.folder, case.suffix,
                record["verdicts"].get("a", "-"), record["verdicts"].get("b", "-"),
                record.get("message", "") or record.get("verdict", "") or
                record.get("py2lv text", "") or ""), flush=True)
    finally:
        server.proc.kill()

    with open(options.out, "w", encoding="utf-8") as handle:
        json.dump(results, handle, ensure_ascii=False, indent=1)
    print("\n汇总（%s）：" % options.out)
    counter = {}
    for record in results:
        for side, verdict in record["verdicts"].items():
            counter[(record["folder"], side, verdict)] = counter.get((record["folder"], side,
                                                                     verdict), 0) + 1
    for key in sorted(counter):
        print("  %-11s 方向 %s %-10s %d" % (key[0], key[1].upper(), key[2], counter[key]))
    failed = [r for r in results if "FAIL" in r["verdicts"].values()]
    print("  FAIL %d 个" % len(failed))
    reused = [r for r in results if r.get("reused")]
    if reused:
        print("  沿用磁盘旧框图 %d 个（生成时报 1357，VI 已在内存）：%s" % (
            len(reused), ", ".join("%s/%s" % (r["folder"], r["suffix"]) for r in reused[:8])))
    for record in failed:
        print("    - %s/%s %s" % (record["folder"], record["suffix"],
                                  (record.get("message") or record.get("verdict") or
                                   record.get("py2lv text") or "")[:200]))
    for record in results:
        for side, verdict in record["verdicts"].items():
            if verdict != "DIVERGE":
                continue
            reason = (a_fail if side == "a" else b_fail).get((record["folder"], record["suffix"]), "")
            if reason:
                print("    ~ %s/%s 方向 %s：%s" % (record["folder"], record["suffix"], side.upper(), reason))
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())

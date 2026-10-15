#!/usr/bin/env python
"""用例 VI 内嵌 Python 代码的运行时入口。

用例 VI 里 `py.Check CSM Argument.vi` / `py.Generate CSM Argument.vi` 的 `python code`
常量只有几行，import 本模块后由它完成工作：

- `run_check`：方向 A 用。判定 LabVIEW 编码出的参数字符串经本仓库解码后是否等于声明数据，
  判定文案写到系统临时目录的 `csm_interop_<方案>.<用例>.verdict.txt`。
- `run_encode`：方向 B 用。按声明数据编码出参数字符串，写到系统临时目录的
  `csm_interop_<方案>.<用例>.text.txt`，交给 LabVIEW 解码。

用例声明与判定逻辑复用 `spec/py_harness.py`（与规格 `labview/specs/*.json` 同源），
临时目录取 `tempfile.gettempdir()`，与 VI 里 `Temporary Directory` 拼出的路径一致。

判定文案：`PASS` 表示两侧一致，`DIVERGE: 原因` 表示命中已登记的差异，`FAIL: 原因` 表示不一致。
"""

import os
import sys
import tempfile

_HERE = os.path.dirname(os.path.abspath(__file__))
for _path in (os.path.join(_HERE, "spec"),):
    if _path not in sys.path:
        sys.path.insert(0, _path)

import py_harness as harness                                             # noqa: E402

#: 临时文件前缀，与 `gen_matrix_vies.py` 里 VI 拼出的文件名一致
PREFIX = "csm_interop"


def verdict_name(packing, key):
    """方向 A 的判定文件名。"""
    return "%s.%s.%s.verdict.txt" % (PREFIX, packing, key)


def text_name(packing, key):
    """方向 B 的参数字符串文件名。"""
    return "%s.%s.%s.text.txt" % (PREFIX, packing, key)


def verdict_path(packing, key):
    return os.path.join(tempfile.gettempdir(), verdict_name(packing, key))


def text_path(packing, key):
    return os.path.join(tempfile.gettempdir(), text_name(packing, key))


def _write(path, text):
    """原子写出：先写临时文件再改名，读侧不会看到写一半的内容。

    显式 UTF-8：判定文案里可能带中文（用例值），按本机代码页写在代码页装不下的机器上会抛
    `UnicodeEncodeError`，而该异常落在 `run_check` / `run_encode` 的 try 之外。
    """
    temporary = path + ".tmp"
    with open(temporary, "w", newline="", encoding="utf-8") as handle:
        handle.write(text)
    os.replace(temporary, path)


def _reason(error):
    return "FAIL: %s: %s" % (type(error).__name__, error)


def run_check(packing, key, argument):
    """方向 A：判定 LabVIEW 编出的参数字符串，返回是否 PASS。"""
    try:
        text = harness.check_decode(packing, key, argument)
    except Exception as error:                                            # noqa: BLE001
        text = _reason(error)
    _write(verdict_path(packing, key), text)
    return text == "PASS"


def run_encode(packing, key):
    """方向 B：编码出参数字符串，返回该文本。"""
    try:
        text = harness.encode(packing, key)
    except Exception as error:                                            # noqa: BLE001
        text = _reason(error)
    _write(text_path(packing, key), text)
    return text


def cleanup(packing, key):
    """删除该用例的两个中间文件。"""
    for path in (verdict_path(packing, key), text_path(packing, key)):
        if os.path.exists(path):
            os.remove(path)

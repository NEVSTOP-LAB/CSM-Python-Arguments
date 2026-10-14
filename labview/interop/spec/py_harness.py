#!/usr/bin/env python
"""LabVIEW 与 Python 的参数编解码在线互检入口。

由 LabVIEW 的 `System Exec.vi` 调用，一次只处理一个用例：

- `encode <packing> <key>`：按用例声明的 Python 侧数据编码，结果写到标准输出。
- `check-decode <packing> <key>`：标准输入是 LabVIEW 编码出的文本，Python 解码后
  与用例声明的数据比对。
- `check-labview-decode <packing> <key>`：标准输入是 LabVIEW 解码出的 variant blob
  字节，Python 解析后与用例声明的数据比对。

判定写到标准输出，一行：`PASS` 表示两侧一致，`DIVERGE: 原因` 表示命中已记录的差异，
`FAIL: 原因` 表示不一致。

用例声明的来源：LabVIEW 侧数据取 `labview/specs/*.json`（与生成 VI 的规格同一份），
Python 侧数据取 `tests/labview_type_cases.py` 与 `tests/labview_*_samples.py` 的实测基线。

用法：python labview/interop/spec/py_harness.py <action> <packing> <key>
"""

import json
import math
import os
import sys
import threading

_HERE = os.path.dirname(os.path.abspath(__file__))
_LABVIEW = os.path.dirname(os.path.dirname(_HERE))
_ROOT = os.path.dirname(_LABVIEW)
for _path in (os.path.join(_ROOT, "src"), os.path.join(_ROOT, "tests"), _LABVIEW, _HERE):
    if _path not in sys.path:
        sys.path.insert(0, _path)

import gen_roundtrip_specs as spec_source                                   # noqa: E402
import labview_api_string_samples as api_samples                            # noqa: E402
import labview_errstr_samples as errstr_samples                             # noqa: E402
import labview_hexstr_samples as hexstr_samples                             # noqa: E402
import labview_safestr_samples as safestr_samples                           # noqa: E402
import labview_type_cases as type_cases                                     # noqa: E402
from csm.arguments import ErrorStr, HexStr, SafeStr, api_string             # noqa: E402
from csm.arguments import datatypes as dt                                   # noqa: E402
from csm.arguments.datatypes import LVTimestamp                               # noqa: E402

SPECS = os.path.join(_ROOT, "labview", "specs")

#: 打包方式 → (方向 A 规格, 方向 B 规格)
SPEC_FILES = {
    "safestr": ("safestr_types.json", "safestr_roundtrip.json"),
    "errstr": ("errstr_types.json", "errstr_roundtrip.json"),
    "hexstr": ("hexstr_encode.json", "hexstr_decode.json"),
    "api": ("api_encode.json", "api_roundtrip.json"),
}

#: 方向 A：LabVIEW 编码出的文本与 Python 解码结果的已知差异
ENCODE_DIVERGENCES = {
    ("api", "api_timestamp"): "LabVIEW 对任何时间戳都输出当前时间，疑似 VI 缺陷",
    ("api", "api_enum_u64"): "LabVIEW 的 variant 不表达 uint64 枚举，常量被当作数值",
    ("api", "api_array_empty"): "空数组：LabVIEW 输出空串，Python 输出 `[]`",
    ("api", "api_array_u8_3d"): "三维数组：LabVIEW 报错 Array Dim > 2",
    ("hexstr", "hex_enum_u64"): "LabVIEW 的 variant 不支持 uint64 枚举",
}

#: 方向 B：Python 编码出的文本经 LabVIEW 解码后的已知差异
DECODE_DIVERGENCES = {
    ("safestr", "py_safe_marker_input"): "文本自身以 <SafeStr> 开头：编码加标记后还原只能剥掉一个标记，"
                                           "该前缀在往返中丢失（LabVIEW 与 Python 两侧一致）",
    ("api", "py_api_enum_u64"): "LabVIEW 的类型原型不是 uint64 枚举，解不出枚举文本",
    ("api", "py_api_timestamp"): "LabVIEW 解出的时间戳与 Python 写出的 RFC3339 文本对不上",
    ("hexstr", "py_hex_enum_u64"): "LabVIEW 的 variant 不支持 uint64 枚举",
    ("hexstr", "py_hex_refnum"): "LabVIEW 的 variant 不支持引用号",
}


class Case(object):
    """一个数据用例在两侧的声明与预期。"""

    __slots__ = ("packing", "key", "datum", "lvtype", "packed", "decoded",
                 "labview_blob", "after_labview", "force")

    def __init__(self, packing, key, datum, lvtype=None, packed=None,
                 decoded=None, labview_blob=None, after_labview=None, force=None):
        self.packing = packing
        self.key = key
        self.datum = datum                #: Python 侧数据
        self.lvtype = lvtype              #: Python 侧类型
        self.packed = packed              #: 方向 A：LabVIEW 编码文本的实测值
        self.decoded = decoded            #: 方向 A：Python 解码该文本应得的值
        self.labview_blob = labview_blob  #: 方向 B：LabVIEW 解码产物的实测 blob
        self.after_labview = after_labview  #: 方向 B：该 blob 解出的值
        self.force = force                #: 方向 A：实测样本使用的 Force Convert


def _spec(name):
    with open(os.path.join(SPECS, name), "r", encoding="utf-8") as handle:
        return json.load(handle)["cases"]


def _find(name, key):
    for item in _spec(name):
        if item["key"] == key:
            return item
    raise KeyError("%s 里没有用例 %s" % (name, key))


def _const_text(item, index=0):
    constant = item["constants"][index]
    if constant.get("literal"):
        return spec_source.lv_text(constant["value"])
    return constant["value"]


def _typed(type_key):
    """类型表里的 Python 侧数据：`(lvtype, value)`。"""
    return type_cases.BY_KEY[type_key]


def _safestr_packed():
    """SAFESTR 编码样本：(文本, 忽略标记) → 实测安全串。"""
    return dict(((text, ignore), encoded)
                for text, ignore, encoded in safestr_samples.MAKE_STRING_ARGUMENTS_SAFE)


def _safestr_origin():
    """SAFESTR 还原样本：(文本, 忽略标记) → 实测还原文本。"""
    return dict(((text, ignore), origin)
                for text, ignore, _, origin in safestr_samples.REVERT_FROM_PYTHON)


def _safestr_revert():
    """SAFESTR 还原样本：实测安全串 → (Force Convert, 实测还原文本)。"""
    return dict((safe, (force, expected))
                for safe, force, expected in safestr_samples.REVERT_ARGUMENTS_SAFE_STRING)


def _safestr_case(key, item, packed, reverted):
    """SAFESTR 方向 A 用例：文本常量经编码 VI 输出的安全串交 Python 还原。

    文本自身以 `SAFESTR` 标记开头时不可还原，只比对编码结果。
    """
    text = _const_text(item)
    ignore = item["constants"][1]["value"] == "true"
    encoded = packed.get((text, ignore), text)
    restorable = not text.upper().startswith("<SAFESTR>")
    force, expected = reverted.get(encoded, (None, text if restorable else None))
    return Case("safestr", key, text, packed=encoded, decoded=expected, force=force)


def direction_a_cases(packing):
    """方向 A 的用例表：LabVIEW 编码出的文本 → Python 解码。"""
    cases = {}
    if packing == "safestr":
        packed = _safestr_packed()
        reverted = _safestr_revert()
        for item in _spec("safestr_types.json"):
            key = item["key"]
            if not key.startswith("safe_"):
                continue
            cases[key] = _safestr_case(key, item, packed, reverted)
    elif packing == "errstr":
        for item in _spec("errstr_types.json"):
            key = item["key"]
            if not key.startswith("err_"):
                continue
            fields = spec_source.cluster_fields(item)
            error = dt.LVError(*fields)
            cases[key] = Case("errstr", key, error,
                              packed=ErrorStr.convert_error_to_argument(error),
                              decoded=(False, 0, "") if fields[1] == 0 else fields)
    elif packing in ("hexstr", "api"):
        name = "hexstr_encode.json" if packing == "hexstr" else "api_encode.json"
        for item in _spec(name):
            key = item["key"]
            lvtype, value = _typed(key.split("_", 1)[1])
            cases[key] = Case(packing, key, value, lvtype=lvtype, decoded=value)
    else:
        raise KeyError(packing)
    return cases


def direction_b_cases(packing):
    """方向 B 的用例表：Python 编码出的文本 → LabVIEW 解码。"""
    cases = {}
    if packing == "safestr":
        origin = _safestr_origin()
        packed = _safestr_packed()
        for item in _spec("safestr_roundtrip.json"):
            key = item["key"]
            source = _find("safestr_types.json", key[len("py_"):])
            text = _const_text(source)
            ignore = source["constants"][1]["value"] == "true"
            cases[key] = Case("safestr", key, text, packed=packed.get((text, ignore), text),
                              after_labview=origin.get((text, ignore), text))
    elif packing == "errstr":
        fields = {}
        expected = dict((item[0], item[2]) for item in errstr_samples.ARGUMENT_FROM_PYTHON)
        for item in _spec("errstr_types.json"):
            if item["key"].startswith("err_"):
                fields[item["key"]] = spec_source.cluster_fields(item)
        for item in _spec("errstr_roundtrip.json"):
            key = item["key"]
            source = key[len("py_"):]
            error = dt.LVError(*fields[source])
            cases[key] = Case("errstr", key, error,
                              packed=ErrorStr.convert_error_to_argument(error),
                              after_labview=expected.get(fields[source], fields[source]))
    elif packing == "hexstr":
        for item in _spec("hexstr_decode.json"):
            key = item["key"]
            type_key = key[len("py_hex_"):]
            lvtype, value = _typed(type_key)
            cases[key] = Case("hexstr", key, value, lvtype=lvtype,
                              packed=HexStr.convert_data_to_hexstr(value, lvtype),
                              labview_blob=hexstr_samples.DECODE[type_key][0],
                              after_labview=value)
    elif packing == "api":
        for item in _spec("api_roundtrip.json"):
            key = item["key"]
            type_key = key[len("py_api_"):]
            lvtype, value = _typed(type_key)
            text = api_string.convert_data_to_api_string_arguments(value, lvtype)
            cases[key] = Case("api", key, value, lvtype=lvtype, packed=text,
                              labview_blob=api_samples.ROUNDTRIP[type_key][0],
                              after_labview=value)
    else:
        raise KeyError(packing)
    return cases


def _labview_text(value):
    """把 LabVIEW 写出的字符串内容拨回文本。

    variant 解析按 UTF-8 解字节，LabVIEW 的字符串字节是本机代码页，
    非 ASCII 内容会被解成代理转义码点。
    """
    if not isinstance(value, str):
        return value
    if not any("\udc80" <= char <= "\udcff" for char in value):
        return value
    raw = value.encode("utf-8", "surrogateescape")
    return raw.decode("mbcs" if os.name == "nt" else "utf-8", "replace")


def _unwrap(value):
    """把 LabVIEW 侧解出的值转成可比对的形态。"""
    if isinstance(value, LVTimestamp):
        return value.to_datetime()
    if isinstance(value, str):
        return _labview_text(value)
    if isinstance(value, (bytes, bytearray)):
        return _unwrap(HexStr.convert_hexstr_to_data(bytes(value).hex().upper()))
    if isinstance(value, list):
        return [_unwrap(item) for item in value]
    if isinstance(value, tuple):
        return tuple(_unwrap(item) for item in value)
    return value


def _same(expected, actual):
    """比较两侧的值：整数按 64 位回绕（LabVIEW 一律用 U64）、浮点按相对误差。"""
    if isinstance(expected, bool) or isinstance(actual, bool):
        return expected is actual
    if isinstance(expected, int) and isinstance(actual, int):
        return (expected & (2 ** 64 - 1)) == (actual & (2 ** 64 - 1))
    if isinstance(expected, float) and isinstance(actual, float):
        if math.isnan(expected) and math.isnan(actual):
            return True
        return math.isclose(expected, actual, rel_tol=1e-9, abs_tol=0.0)
    if isinstance(expected, (list, tuple)) and isinstance(actual, (list, tuple)):
        return len(expected) == len(actual) and all(
            _same(left, right) for left, right in zip(expected, actual))
    return expected == actual


def _text(value):
    if isinstance(value, dt.LVError):
        return "(status=%s, code=%s, source=%r)" % (value.status, value.code, value.source)
    return repr(value)


def encode(packing, key):
    """Python 侧编码：返回要交给 LabVIEW 解码的文本。"""
    return direction_b_cases(packing)[key].packed


def check_decode(packing, key, labview_text):
    """方向 A 的判定：LabVIEW 编码出的文本经 Python 解码后是否等于声明的数据。"""
    verdict = _verdict(packing, key, ENCODE_DIVERGENCES)
    if verdict != "PASS":
        return verdict
    try:
        case = direction_a_cases(packing)[key]
    except KeyError as error:
        return "FAIL: 没有用例声明 %s" % error
    try:
        return _check_decode(packing, key, case, labview_text)
    except Exception as error:                                # noqa: BLE001
        return "FAIL: %s: %s" % (type(error).__name__, error)


def _check_decode(packing, key, case, labview_text):
    if packing == "safestr":
        if case.decoded is not None:
            force = case.force
            if force is None:
                force = (case.decoded != labview_text
                         and not labview_text.upper().startswith("<SAFESTR>"))
            reverted = SafeStr.revert_arguments_safe_string(labview_text, force_convert=force)
            if reverted != case.decoded:
                return "FAIL: 还原为 %r，预期 %r" % (reverted, case.decoded)
        if case.packed is not None and labview_text != case.packed:
            return "FAIL: LabVIEW 编码 %r，实测 %r" % (labview_text, case.packed)
        return "PASS"
    if packing == "errstr":
        error = ErrorStr.convert_argument_to_error(labview_text)
        got = (error.status, error.code, error.source)
        if got != case.decoded:
            return "FAIL: 解出 %s，预期 %s" % (got, case.decoded)
        return "PASS"
    if packing == "hexstr":
        got = HexStr.convert_hexstr_to_data(labview_text)
    else:
        got = api_string.convert_api_string_arguments_to_data(labview_text, case.lvtype,
                                                              prototype=case.datum)
    if not _same(_unwrap(case.decoded), _unwrap(got)):
        return "FAIL: 解出 %s，预期 %s" % (_text(got), _text(case.decoded))
    return "PASS"


def check_labview_decode(packing, key, blob):
    """方向 B 的判定：Python 编码出的文本经 LabVIEW 解码后是否等于声明的数据。"""
    verdict = _verdict(packing, key, DECODE_DIVERGENCES)
    if verdict != "PASS":
        return verdict
    try:
        case = direction_b_cases(packing)[key]
    except KeyError as error:
        return "FAIL: 没有用例声明 %s" % error
    try:
        return _check_labview_decode(packing, case, blob)
    except Exception as error:                                # noqa: BLE001
        return "FAIL: %s: %s" % (type(error).__name__, error)


def _check_labview_decode(packing, case, blob):
    if packing == "safestr":
        got = _unwrap(HexStr.convert_hexstr_to_data(blob.hex().upper()))
        if got != case.after_labview:
            return "FAIL: LabVIEW 还原为 %r，预期 %r" % (got, case.after_labview)
        return "PASS"
    if packing == "errstr":
        value = _unwrap(HexStr.convert_hexstr_to_data(blob.hex().upper()))
        if value != tuple(case.after_labview):
            return "FAIL: LabVIEW 解出 %s，预期 %s" % (value, tuple(case.after_labview))
        return "PASS"
    if case.labview_blob is not None and blob.hex().upper() != case.labview_blob.upper():
        return "FAIL: LabVIEW 产物 %s，实测 %s" % (blob.hex().upper(), case.labview_blob.upper())
    got = _unwrap(HexStr.convert_hexstr_to_data(blob.hex().upper()))
    if not _same(_unwrap(case.after_labview), got):
        return "FAIL: 解出 %s，预期 %s" % (_text(got), _text(case.after_labview))
    return "PASS"


def _verdict(packing, key, divergences):
    reason = divergences.get((packing, key))
    return "DIVERGE: %s" % reason if reason else "PASS"


def _read_input(timeout=0.5):
    """取 LabVIEW 从标准输入写入的数据。

    `System Exec.vi` 不关闭子进程的标准输入，等到 EOF 会一直阻塞，
    因此只在给定时间内收一次。收到空表示 LabVIEW 写出的是空文本。
    """
    chunks = []

    def reader():
        try:
            chunks.append(sys.stdin.buffer.read())
        except Exception:                                     # noqa: BLE001
            pass

    thread = threading.Thread(target=reader, daemon=True)
    thread.start()
    thread.join(timeout)
    return b"".join(chunks)


def _write(text):
    sys.stdout.buffer.write(text.encode("mbcs" if os.name == "nt" else "utf-8"))
    sys.stdout.buffer.flush()


def main(argv):
    action, packing = argv[1], argv[2]
    key = argv[3] if len(argv) > 3 else ""
    if action == "encode":
        _write(encode(packing, key))
    elif action == "check-decode":
        _write(check_decode(packing, key, _read_input().decode(
            "mbcs" if os.name == "nt" else "utf-8", "surrogateescape")))
    elif action == "check-labview-decode":
        _write(check_labview_decode(packing, key, _read_input()))
    else:
        raise SystemExit("未知动作：%s" % action)


if __name__ == "__main__":
    main(sys.argv)

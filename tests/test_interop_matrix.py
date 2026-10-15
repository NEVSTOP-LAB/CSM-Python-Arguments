"""互检用例矩阵的自检：不依赖 LabVIEW 的接线一致性与判定入口检查。

AIXML 的连线模型是「同名线名即同一条线」，接线错误只有 LabVIEW 才报；这里用静态检查
把同类错误挡在生成阶段：每个被读的线必须有且只有一个生产者（`uid.terminal` 后是线名，
不是元素指针）。

另附 `check.py` 的判定入口检查：它写出的临时文件名与 VI 里拼出的名字必须一致。
"""

import os
import sys
import xml.etree.ElementTree as ElementTree

import pytest

_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(_ROOT, "labview", "interop"))

import bridge_install                                                    # noqa: E402
import check                                                             # noqa: E402
import gen_matrix_vies as gen                                            # noqa: E402
import py_harness as harness                                             # noqa: E402
import run_matrix_vies as runner                                         # noqa: E402

CASES = gen.cases()


def _ids(cases):
    return ["%s/%s" % (case.folder, case.suffix) for case in cases]


def _nets(text):
    """`terminal:net,terminal:net` → 线名列表，跳过未接线的空线名。"""
    names = []
    for entry in text.split(","):
        if ":" not in entry:
            continue
        net = entry.split(":", 1)[1]
        if net:
            names.append(net)
    return names


def test_every_case_has_a_direction():
    """每个用例至少有一个可测方向。"""
    for case in CASES:
        assert case.key_a or case.key_b, case.suffix


@pytest.mark.parametrize("case", CASES, ids=_ids(CASES))
def test_wiring_is_consistent(case):
    """每个被读的线恰好有一个生产者，uid 唯一。"""
    root = ElementTree.fromstring(gen.emit(case))
    produced = {}
    consumed = []
    for element in root:
        if element.tag == "Indicator":
            consumed.extend(_nets(element.get("inputs", "")))
            continue
        for net in _nets(element.get("outputs", "")):
            produced.setdefault(net, []).append(element.tag)
        consumed.extend(_nets(element.get("inputs", "")))
    duplicated = dict((net, owners) for net, owners in produced.items() if len(owners) > 1)
    assert not duplicated, "一个线名有多个生产者：%s" % duplicated
    dangling = sorted(set(consumed) - set(produced))
    assert not dangling, "被读但没有生产者的线：%s" % dangling
    uids = [element.get("uid") for element in root]
    assert len(uids) == len(set(uids)), "uid 重复"


@pytest.mark.parametrize("case", CASES, ids=_ids(CASES))
def test_python_code_constant_is_ascii(case):
    """内嵌的 Python 源码必须是 ASCII：LabVIEW 按本机代码页把它交给 CPython，CPython 按 UTF-8 读。"""
    root = ElementTree.fromstring(gen.emit(case))
    for element in root:
        if element.tag == "Constant" and element.get("_name") == "python code":
            assert element.get("value").isascii(), \
                "用例 %s 的内嵌 Python 源码含非 ASCII" % case.suffix
            return
    pytest.fail("用例 %s 里没有 python code 常量" % case.suffix)


@pytest.mark.parametrize("case", CASES, ids=_ids(CASES))
def test_bridge_subvi_is_called_directly(case):
    """桥子 VI 直接 `Call`（不按路径打开引用调用），用例 VI 不做文件读写。"""
    root = ElementTree.fromstring(gen.emit(case))
    targets = [element.get("target") for element in root if element.tag == "Call"]
    nodes = [element.get("_name") for element in root if element.tag == "Node"]
    if case.case_a:
        assert gen.SUBVI_CHECK_NAME in targets
    if case.case_b:
        assert gen.SUBVI_GEN_NAME in targets
    for absent in ("Open VI Reference", "Close Reference", "Build Path",
                   "Read from Text File", "Temporary Directory"):
        assert absent not in nodes, "用例 VI 里不应再出现 %s" % absent


def test_bridge_install_matches_the_generator():
    """`Call` 的 target 与 `bridge_install.py` 装到 user.lib 的子 VI 是同一批文件。"""
    assert set(bridge_install.SUBVIS) == {gen.SUBVI_CHECK_NAME, gen.SUBVI_GEN_NAME}
    assert sorted(bridge_install.source_paths()) == sorted([gen.SUBVI_CHECK, gen.SUBVI_GEN])
    library = ElementTree.fromstring(bridge_install.lvlib_xml())
    assert library.tag == "Library"
    members = dict((item.get("Name"), item.get("URL")) for item in library.findall("Item"))
    assert set(members) == set(bridge_install.SUBVIS)
    for name, url in sorted(members.items()):
        assert url == "../%s" % name, "lvlib 成员的 URL 基准只能是 lvlib 所在文件夹"


def test_temp_file_names_match_the_legacy_names():
    """`check.py` 的临时文件名与 Runner 读作判定原因时的预期一致。"""
    assert check.verdict_name("hexstr", "hex_i32") == "csm_interop.hexstr.hex_i32.verdict.txt"
    assert check.text_name("hexstr", "py_hex_i32") == "csm_interop.hexstr.py_hex_i32.text.txt"
    assert os.path.dirname(check.verdict_path("hexstr", "hex_i32")) == os.path.dirname(
        check.text_path("hexstr", "py_hex_i32"))


@pytest.mark.parametrize("method,side", [("safestr", "a"), ("errstr", "b"), ("hexstr", "a"),
                                         ("api", "b")])
def test_declared_divergences_name_existing_cases(method, side):
    """登记的发散必须对应用例表里的用例。"""
    keys = set(case.key_a if side == "a" else case.key_b for case in CASES)
    table = harness.ENCODE_DIVERGENCES if side == "a" else harness.DECODE_DIVERGENCES
    for packing, key in table:
        if packing != method:
            continue
        assert key in keys, "登记了不存在的用例 %s/%s" % (packing, key)


def test_expected_failures_split_by_direction():
    """方向 A 只看 `ENCODE_DIVERGENCES`，方向 B 还要看 `DECODE_DIVERGENCES`。"""
    a_fail, b_fail = runner.expected_failures()
    assert set(a_fail) < set(b_fail)
    assert ("hexstr", "enum_u64") in a_fail
    assert ("hexstr", "refnum") in b_fail
    assert runner.judge(True, True) == "PASS"
    assert runner.judge(True, False) == "FAIL"
    assert runner.judge(False, False) == "DIVERGE"
    assert runner.judge(False, True) == "CONVERGED"


def test_matrix_divergences_name_existing_cases():
    """按数据类型另登记的差异必须对应用例表里的用例与方向。"""
    keys = {}
    for case in CASES:
        keys[(case.folder, case.suffix)] = (case.key_a, case.key_b)
    for folder, suffix, side in runner.MATRIX_DIVERGENCES:
        assert (folder, suffix) in keys, "登记了不存在的用例 %s/%s" % (folder, suffix)
        assert keys[(folder, suffix)][0 if side == "a" else 1], \
            "登记的 %s/%s 方向 %s 不存在" % (folder, suffix, side)


def test_check_writes_the_verdict_file():
    """`run_check` 的判定落在约定的临时文件里（UTF-8），`cleanup` 能删掉。"""
    text = check.run_encode("hexstr", "py_hex_i32")
    with open(check.text_path("hexstr", "py_hex_i32"), encoding="utf-8") as handle:
        assert handle.read() == text
    assert check.run_check("hexstr", "hex_i32", text) is True
    with open(check.verdict_path("hexstr", "hex_i32"), encoding="utf-8") as handle:
        assert handle.read() == "PASS"
    assert check.run_check("hexstr", "hex_i32", "zz") is False
    with open(check.verdict_path("hexstr", "hex_i32"), encoding="utf-8") as handle:
        assert handle.read().startswith("FAIL")
    check.cleanup("hexstr", "hex_i32")
    check.cleanup("hexstr", "py_hex_i32")
    assert not os.path.exists(check.verdict_path("hexstr", "hex_i32"))
    assert not os.path.exists(check.text_path("hexstr", "py_hex_i32"))


def test_lvlib_lists_exactly_the_case_vies():
    """每个方案的 lvlib 收本文件夹的用例 VI 为成员，成员 URL 相对 lvlib 文件自身。"""
    grouped = {}
    for case in CASES:
        grouped.setdefault(case.folder, set()).add("%s.vi" % case.suffix)
    for folder, names in sorted(grouped.items()):
        path = os.path.join(_ROOT, "labview", "interop", folder, "%s.lvlib" % folder)
        assert os.path.exists(path), "缺少 %s" % path
        with open(path, encoding="utf-8") as handle:
            library = ElementTree.parse(handle).getroot()
        assert library.tag == "Library"
        members = {}
        for item in library.findall("Item"):
            assert item.get("Type") == "VI"
            members[item.get("Name")] = item.get("URL")
        assert set(members) == names, "%s 的成员与用例表不一致" % folder
        for name, url in sorted(members.items()):
            assert url == "../%s" % name, "%s 的 URL 基准只能是 lvlib 所在文件夹" % name


def test_project_references_every_library():
    """工程按「工程节点」为基准引用四个库：`../interop/<方案>/<方案>.lvlib`。"""
    path = os.path.join(_ROOT, "labview", "labview.lvproj")
    with open(path, encoding="utf-8") as handle:
        text = handle.read()
    folders = sorted(set(case.folder for case in CASES))
    for folder in folders:
        assert '<Item Name="%s.lvlib" Type="Library" URL="../interop/%s/%s.lvlib"/>' % (
            folder, folder, folder) in text, "工程没有按约定引用 %s.lvlib" % folder
    for url in [line.split('URL="', 1)[1].split('"', 1)[0]
                for line in text.splitlines() if 'Type="Library"' in line]:
        assert url.startswith("../"), \
            "工程条目的 URL 相对工程节点，写成 %s 会被解析到 <...>.lvproj/ 下" % url

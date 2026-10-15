#!/usr/bin/env python
"""把两个 Python 桥子 VI 安装到 LabVIEW 的 `user.lib`。

AIXML 的 `Call` 只认属于当前打开工程的 VI，或 `user.lib` 里安装的库 VI（实测，见
`labview/README.md`）。用例 VI 要直接 `Call` 这两个桥子 VI，就把它们装进 `user.lib`。

- 安装位置：`<user.lib>/CSM Python Bridge/`，里面是 `CSM Python Bridge.lvlib` 与两个子 VI 的副本。
- 副本是仓库 `labview/templates/` 两个文件的逐字节拷贝，仓库仍是唯一源；`ensure_installed()` 在副本
  过期或缺失时重装。
- user.lib 路径取 `LABVIEW_USER_LIB` 环境变量，缺省是本机 LabVIEW 2026 的 user.lib。

用法：
    python labview/interop/bridge_install.py           # 安装 / 更新
    python labview/interop/bridge_install.py --check   # 只检查是否与仓库一致
"""

import argparse
import os
import shutil
import sys

_HERE = os.path.dirname(os.path.abspath(__file__))
_LABVIEW = os.path.dirname(_HERE)

#: 装到 user.lib 下的子文件夹名与库文件名
FOLDER_NAME = "CSM Python Bridge"
LIB_NAME = "CSM Python Bridge.lvlib"
#: 生成的 lvlib 的 LVVersion，与 `labview/labview.lvproj` 一致
LVLIB_VERSION = "26008000"
#: 要安装的子 VI（仓库 `labview/templates/` 里的文件名）
SUBVIS = ("py.Check CSM Argument.vi", "py.Generate CSM Argument.vi")
DEFAULT_USER_LIB = r"C:\Program Files\National Instruments\LabVIEW 2026\user.lib"


def user_lib(override=None):
    return override or os.environ.get("LABVIEW_USER_LIB") or DEFAULT_USER_LIB


def target_dir(root):
    return os.path.join(root, FOLDER_NAME)


def source_paths():
    return [os.path.join(_LABVIEW, "templates", name) for name in SUBVIS]


def lvlib_xml():
    """成员 URL 相对 lvlib 文件自身（`../<文件名>`）。"""
    lines = ["<?xml version='1.0' encoding='UTF-8'?>",
             '  <Library LVVersion="%s">' % LVLIB_VERSION]
    for name in SUBVIS:
        lines.append('    <Item Name="%s" Type="VI" URL="../%s"/>' % (name, name))
    lines.append("  </Library>")
    return "\n".join(lines) + "\n"


def stale_files(root):
    """与仓库不一致（含缺失）的目标文件列表：两个子 VI 与 lvlib 都算。"""
    directory = target_dir(root)
    stale = []
    for source, name in zip(source_paths(), SUBVIS):
        target = os.path.join(directory, name)
        if not os.path.exists(target):
            stale.append(target)
            continue
        with open(source, "rb") as left, open(target, "rb") as right:
            if left.read() != right.read():
                stale.append(target)
    library = os.path.join(directory, LIB_NAME)
    if not os.path.exists(library):
        stale.append(library)
    else:
        with open(library, encoding="utf-8") as handle:
            if handle.read() != lvlib_xml():
                stale.append(library)
    return stale


def install(root):
    directory = target_dir(root)
    os.makedirs(directory, exist_ok=True)
    for source, name in zip(source_paths(), SUBVIS):
        shutil.copyfile(source, os.path.join(directory, name))
    with open(os.path.join(directory, LIB_NAME), "w", encoding="utf-8", newline="\n") as handle:
        handle.write(lvlib_xml())
    return directory


def ensure_installed(root=None):
    """Runner 用：副本缺失或过期就重装，装不了就抛 RuntimeError 并给出提示。"""
    root = user_lib(root)
    if not stale_files(root):
        return target_dir(root)
    try:
        return install(root)
    except OSError as error:
        raise RuntimeError(
            "两个桥子 VI 必须装在 LabVIEW 的 user.lib 里（AIXML 的 `Call` 只认 user.lib 里的库 VI）：\n"
            "  安装：python labview/interop/bridge_install.py\n"
            "  其它机器用 LABVIEW_USER_LIB 指定 user.lib 路径。\n"
            "  安装失败原因：%s" % error)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--user-lib", default=None, help="user.lib 路径（缺省取 LABVIEW_USER_LIB）")
    parser.add_argument("--check", action="store_true", help="只检查与仓库是否一致")
    options = parser.parse_args(argv)

    root = user_lib(options.user_lib)
    stale = stale_files(root)
    if options.check:
        if stale:
            print("以下文件缺失或与仓库不一致：")
            for path in stale:
                print("  %s" % path)
            return 1
        print("已与仓库一致：%s" % target_dir(root))
        return 0

    directory = install(root)
    print("已安装：%s" % directory)
    for name in SUBVIS + (LIB_NAME,):
        print("  %s" % os.path.join(directory, name))
    return 0


if __name__ == "__main__":
    sys.exit(main())

"""LabVIEW variant 二进制格式编解码的实现（私有包）。

入口是 `csm.arguments.lv_variant`，它转出本包的模块与函数。

    lvtype    类型模型与 Python 值/注解到类型的推导
    typedef   类型描述符（TD）的编解码
    blob      variant 完整 blob 的编解码
    data      数据区编解码
    bounds    读取边界、计数与嵌套深度的校验
"""

from . import blob, bounds, data, lvtype, typedef

__all__ = ["blob", "bounds", "data", "lvtype", "typedef"]

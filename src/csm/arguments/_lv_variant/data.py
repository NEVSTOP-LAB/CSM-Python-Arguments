"""LabVIEW variant 数据区与路径的 C API 适配。"""

from .._c_native import c_api


def encode_data(lvtype, value):
    """通过 C 库按指定 LabVIEW 类型编码数据区。"""
    return c_api.encode_data(value, lvtype)


def decode_data(lvtype, data, offset=0):
    """通过 C 库按指定 LabVIEW 类型解码数据区。"""
    return c_api.decode_data(data, lvtype, offset)


def path_components(text):
    """把路径文本拆成 LabVIEW 路径组件。"""
    return c_api.path_components(text)


def components_to_path(components):
    """把 LabVIEW 路径组件组合为路径文本。"""
    return c_api.components_to_path(components)


__all__ = ["encode_data", "decode_data", "path_components", "components_to_path"]

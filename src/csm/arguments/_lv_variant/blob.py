"""LabVIEW variant blob 编解码的 C API 适配。"""

import typing

from .._c_native import c_api
from . import lvtype as _types


COOKIE = b"\x26\x00\x80\x00"


class Variant(typing.NamedTuple):
    """解析后的 variant blob。"""

    lvtype: typing.Any
    data: bytes
    data_offset: int
    attributes: typing.Any
    size: int


def build_blob(value, lvtype=None, attributes=None):
    """通过 C 库构造完整 variant blob。"""
    if lvtype is None:
        lvtype = _types.infer(value)
    return c_api.build_blob(value, lvtype, attributes)


def parse_blob(data, offset=0):
    """通过 C 库解析 variant blob 的类型、数据区与属性表。"""
    return c_api.parse_blob(data, offset)


def blob_size(data, offset=0, depth=0):
    """返回 C 库解析出的完整 variant blob 长度。"""
    if depth:
        raise ValueError("C variant 解析器不接受外部嵌套深度")
    return c_api.blob_size(data, offset)


def decode_blob(data, offset=0, depth=0):
    """通过 C 库解码 variant blob，返回值、类型与属性。"""
    if depth:
        raise ValueError("C variant 解析器不接受外部嵌套深度")
    return c_api.decode_blob(data, offset)


def encode_variant(value, lvtype=None):
    """编码一个值并返回完整 variant blob。"""
    return build_blob(value, lvtype)


def split_blob(data):
    """拆出 variant 根类型与数据区。"""
    return c_api.split_blob(data)


__all__ = [
    "COOKIE", "Variant", "build_blob", "parse_blob", "blob_size",
    "decode_blob", "encode_variant", "split_blob",
]

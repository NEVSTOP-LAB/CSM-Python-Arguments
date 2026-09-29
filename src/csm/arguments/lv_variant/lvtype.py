"""LabVIEW 数据类型模型。

本模块定义 LabVIEW 类型系统在 Python 侧的表示，供类型描述符（TD）与数据区编解码使用。
类型码取值与 TD 语法见 `docs/variant-binary-format.md`。
"""

import collections
import datetime as _datetime
import typing

from .. import datatypes
from ..errors import ArgumentFormatError

# ---------------------------------------------------------------------------
# 类型码
# ---------------------------------------------------------------------------

TYPE_NULL = 0x00
TYPE_I8 = 0x01
TYPE_I16 = 0x02
TYPE_I32 = 0x03
TYPE_I64 = 0x04
TYPE_U8 = 0x05
TYPE_U16 = 0x06
TYPE_U32 = 0x07
TYPE_U64 = 0x08
TYPE_SGL = 0x09
TYPE_DBL = 0x0A
TYPE_EXT = 0x0B
TYPE_CSG = 0x0C
TYPE_CDB = 0x0D
TYPE_CXT = 0x0E
TYPE_ENUM_U8 = 0x15
TYPE_ENUM_U16 = 0x16
TYPE_ENUM_U32 = 0x17
TYPE_ENUM_U64 = 0x18
TYPE_BOOLEAN = 0x21
TYPE_STRING = 0x30
TYPE_PATH = 0x32
TYPE_PICTURE = 0x33
TYPE_ARRAY = 0x40
TYPE_CLUSTER = 0x50
TYPE_VARIANT = 0x53
TYPE_WAVEFORM = 0x54
TYPE_REFNUM = 0x70

#: Waveform 与 Timestamp 共用的类型码 0x54，由 TD 的子类型区分
SUBTYPE_WAVEFORM = 0x0003
SUBTYPE_TIMESTAMP = 0x0006

#: 类型码 -> 数据区定长字节数；仅收录定长类型。
FIXED_DATA_SIZE = {
    TYPE_NULL: 0,
    TYPE_I8: 1,
    TYPE_I16: 2,
    TYPE_I32: 4,
    TYPE_I64: 8,
    TYPE_U8: 1,
    TYPE_U16: 2,
    TYPE_U32: 4,
    TYPE_U64: 8,
    TYPE_SGL: 4,
    TYPE_DBL: 8,
    TYPE_EXT: 16,
    TYPE_CSG: 8,
    TYPE_CDB: 16,
    TYPE_CXT: 32,
    TYPE_ENUM_U8: 1,
    TYPE_ENUM_U16: 2,
    TYPE_ENUM_U32: 4,
    TYPE_ENUM_U64: 8,
    TYPE_BOOLEAN: 1,
    TYPE_REFNUM: 4,
}

#: 类型码 -> 大端 struct 格式（定长数值）
NUMERIC_FORMAT = {
    TYPE_I8: ">b",
    TYPE_I16: ">h",
    TYPE_I32: ">i",
    TYPE_I64: ">q",
    TYPE_U8: ">B",
    TYPE_U16: ">H",
    TYPE_U32: ">I",
    TYPE_U64: ">Q",
    TYPE_SGL: ">f",
    TYPE_DBL: ">d",
    TYPE_CSG: ">ff",
    TYPE_CDB: ">dd",
    TYPE_ENUM_U8: ">B",
    TYPE_ENUM_U16: ">H",
    TYPE_ENUM_U32: ">I",
    TYPE_ENUM_U64: ">Q",
}

#: 带物理单位的类型码（19..1E）到基础类型码；该族未实现，仅作类型表参考
PHYSICAL_UNIT_BASE = {
    0x19: TYPE_SGL,
    0x1A: TYPE_DBL,
    0x1B: TYPE_EXT,
    0x1C: TYPE_CSG,
    0x1D: TYPE_CDB,
    0x1E: TYPE_CXT,
}

ENUM_TYPE_CODES = (TYPE_ENUM_U8, TYPE_ENUM_U16, TYPE_ENUM_U32, TYPE_ENUM_U64)

STRING_LIKE_TYPE_CODES = (TYPE_STRING, TYPE_PATH, TYPE_PICTURE)


def is_numeric_family(type_code):
    """数值族类型码：`0x01..0x1F`（含枚举与带单位数值）。

    数值族在 variant blob 的 TD 记录中，`type_specific` 之后多 1 个字节。
    """
    return 0x01 <= type_code <= 0x1F


# ---------------------------------------------------------------------------
# 类型节点
# ---------------------------------------------------------------------------


class LVType(object):
    """LabVIEW 类型节点基类。

    Attributes
    ----------
    name : str or None
        类型自带的名字（对应 TD 的 name 块）；无名时为 None。
    """

    type_code = -1
    #: TD 子类型字段；仅 0x54 使用，其余类型为 None
    sub_type = None

    def __init__(self, name=None):
        self.name = name

    def named(self, name):
        """返回带名字的副本。"""
        clone = self.copy()
        clone.name = name
        return clone

    def copy(self):
        raise NotImplementedError

    @property
    def children(self):
        """子类型列表（数组元素、簇字段）；标量返回空列表。"""
        return []

    def data_size(self, value):
        """给定值在本类型下占用的数据区字节数。"""
        return FIXED_DATA_SIZE[self.type_code]

    def _key(self):
        return (self.type_code, self.sub_type, self.name)

    def __repr__(self):
        label = self.__class__.__name__
        if self.name:
            label += "(%r)" % (self.name,)
        return "<%s 0x%02X>" % (label, self.type_code)

    def __eq__(self, other):
        return isinstance(other, LVType) and self._key() == other._key()

    def __ne__(self, other):
        return not self.__eq__(other)

    def __hash__(self):
        return hash(self._key())


class LVNull(LVType):
    """空变体的类型（类型码 0x00）。"""

    type_code = TYPE_NULL

    def copy(self):
        return LVNull(self.name)


class LVNumeric(LVType):
    """定长数值、布尔与引用类型（含带物理单位的数值）。"""

    def __init__(self, type_code, name=None):
        LVType.__init__(self, name)
        self.type_code = type_code

    def copy(self):
        return LVNumeric(self.type_code, self.name)


class LVBoolean(LVNumeric):
    """布尔。"""

    def __init__(self, name=None):
        LVNumeric.__init__(self, TYPE_BOOLEAN, name)


class LVRefnum(LVNumeric):
    """引用号。"""

    def __init__(self, name=None):
        LVNumeric.__init__(self, TYPE_REFNUM, name)


class LVString(LVType):
    """String / Path / Pict。"""

    def __init__(self, type_code=TYPE_STRING, name=None):
        LVType.__init__(self, name)
        self.type_code = type_code

    def copy(self):
        return LVString(self.type_code, self.name)

    def data_size(self, value):
        return 4 + (len(value) if value is not None else 0)


class LVEnum(LVType):
    """枚举；`items` 为项名序列，索引即数据值。"""

    def __init__(self, type_code=TYPE_ENUM_U16, items=(), name=None):
        LVType.__init__(self, name)
        self.type_code = type_code
        self.items = tuple(items)

    def copy(self):
        return LVEnum(self.type_code, self.items, self.name)

    def _key(self):
        return (self.type_code, self.sub_type, self.name, self.items)


class LVArray(LVType):
    """数组；`ndims` 为维数，`element` 为元素类型。"""

    type_code = TYPE_ARRAY

    def __init__(self, element, ndims=1, name=None):
        LVType.__init__(self, name)
        self.element = element
        self.ndims = ndims

    def copy(self):
        return LVArray(self.element, self.ndims, self.name)

    @property
    def children(self):
        return [self.element]

    def data_size(self, value):
        size = 4 * self.ndims
        for item in flatten_for_ndims(value, self.ndims):
            size += self.element.data_size(item)
        return size

    def _key(self):
        return (self.type_code, self.sub_type, self.name, self.ndims, self.element)


class LVCluster(LVType):
    """簇；`fields` 为 `(字段名, 类型)` 序列。

    `py_type` 指向解码时使用的 NamedTuple 类；为 None 时按 TD 中的字段名动态构造。
    """

    type_code = TYPE_CLUSTER

    def __init__(self, fields=(), name=None, py_type=None):
        LVType.__init__(self, name)
        self.fields = tuple((str(fn), ft) for fn, ft in fields)
        self.py_type = py_type

    def copy(self):
        return LVCluster(self.fields, self.name, self.py_type)

    @property
    def children(self):
        return [ft for _, ft in self.fields]

    def field_names(self):
        return [fn for fn, _ in self.fields]

    def data_size(self, value):
        size = 0
        for index, (fname, ftype) in enumerate(self.fields):
            size += ftype.data_size(cluster_field(value, index, fname))
        return size

    def _key(self):
        return (self.type_code, self.sub_type, self.name, self.fields)


class LVVariant(LVType):
    """变体；数据区为内层完整 blob。"""

    type_code = TYPE_VARIANT

    def copy(self):
        return LVVariant(self.name)

    def data_size(self, value):
        return len(variant_blob_bytes(value))


class LVTimestamp(LVType):
    """LabVIEW 时间戳：类型码 0x54、子类型 0x0006，数据区 16 字节。"""

    type_code = TYPE_WAVEFORM
    sub_type = SUBTYPE_TIMESTAMP

    def copy(self):
        return LVTimestamp(self.name)

    def data_size(self, value):
        return 16


class LVWaveform(LVType):
    """LabVIEW 波形：类型码 0x54、子类型 0x0003。

    数据区为 `t0(16) + dt(8) + Y(i32 计数 + 元素) + error(9) + attributes(内层 variant blob)`。
    """

    type_code = TYPE_WAVEFORM
    sub_type = SUBTYPE_WAVEFORM

    def __init__(self, element=None, name=None):
        LVType.__init__(self, name)
        self.element = element or DBL

    def copy(self):
        return LVWaveform(self.element, self.name)

    @property
    def children(self):
        return [self.element]

    def data_size(self, value):
        t0, dt, y, error, attributes = waveform_parts(value)
        size = 16 + 8 + 4 + 1 + 4 + 4
        for item in y:
            size += self.element.data_size(item)
        size += len(variant_blob_bytes(attributes))
        return size

    def _key(self):
        return (self.type_code, self.sub_type, self.name, self.element)


# ---------------------------------------------------------------------------
# 常用类型单例
# ---------------------------------------------------------------------------

Null = LVNull()
I8 = LVNumeric(TYPE_I8)
I16 = LVNumeric(TYPE_I16)
I32 = LVNumeric(TYPE_I32)
I64 = LVNumeric(TYPE_I64)
U8 = LVNumeric(TYPE_U8)
U16 = LVNumeric(TYPE_U16)
U32 = LVNumeric(TYPE_U32)
U64 = LVNumeric(TYPE_U64)
SGL = LVNumeric(TYPE_SGL)
DBL = LVNumeric(TYPE_DBL)
EXT = LVNumeric(TYPE_EXT)
CSG = LVNumeric(TYPE_CSG)
CDB = LVNumeric(TYPE_CDB)
CXT = LVNumeric(TYPE_CXT)
Boolean = LVBoolean()
String = LVString(TYPE_STRING)
Path = LVString(TYPE_PATH)
Picture = LVString(TYPE_PICTURE)
Variant = LVVariant()
Refnum = LVRefnum()
TimestampType = LVTimestamp()

#: 按类型码索引的定长数值类型（0x54 与容器不在其中）
FIXED_TYPES = {}


def numeric_of(type_code):
    """按类型码取定长数值类型实例；每次返回独立副本。"""
    if type_code not in FIXED_DATA_SIZE:
        raise ValueError("type code 0x%02X is not a fixed-size type" % type_code)
    if type_code not in FIXED_TYPES:
        if type_code == TYPE_BOOLEAN:
            FIXED_TYPES[type_code] = Boolean
        elif type_code == TYPE_REFNUM:
            FIXED_TYPES[type_code] = Refnum
        else:
            FIXED_TYPES[type_code] = LVNumeric(type_code)
    return FIXED_TYPES[type_code].copy()


for _code in FIXED_DATA_SIZE:
    if _code not in (TYPE_NULL, TYPE_BOOLEAN, TYPE_REFNUM) and _code not in ENUM_TYPE_CODES:
        FIXED_TYPES.setdefault(_code, LVNumeric(_code))


def array_of(element, ndims=1, name=None):
    """构造数组类型。"""
    return LVArray(element, ndims, name)


def cluster_of(fields, name=None, py_type=None):
    """构造簇类型；`fields` 为 `(字段名, 类型)` 序列。"""
    return LVCluster(fields, name, py_type)


def enum_of(items, type_code=TYPE_ENUM_U16, name=None):
    """构造枚举类型。"""
    return LVEnum(type_code, items, name)


def waveform_of(element=None, name=None):
    """构造波形类型。"""
    return LVWaveform(element, name)


# ---------------------------------------------------------------------------
# 值与类型的辅助操作
# ---------------------------------------------------------------------------


def flatten_array(value):
    """把数组值展平为一维序列（行优先）。"""
    if value is None:
        return []
    if not isinstance(value, (list, tuple)):
        return [value]
    out = []
    for item in value:
        if isinstance(item, (list, tuple)):
            out.extend(flatten_array(item))
        else:
            out.append(item)
    return out


def checked_array_shape(value, ndims):
    """按维数取数组形状，并校验各层的尺寸一致。

    Parameters
    ----------
    value : object
        待检查的数组值；None 视作空数组。
    ndims : int
        声明的维数。

    Returns
    -------
    list
        从外到内各维的尺寸。

    Raises
    ------
    ArgumentFormatError
        值的嵌套层数与声明的维数不符，或各分支维度尺寸不一致（非矩形）。
    """
    return _checked_shape(value, ndims, True)


def _checked_shape(value, ndims, top):
    """`checked_array_shape` 的递归实现；只有最外层允许一维数组给出标量。"""
    if value is None:
        return [0] * max(ndims, 1)
    if not isinstance(value, (list, tuple)):
        if ndims <= 1 and top:
            return [1]
        raise ArgumentFormatError("数组的维数为 %d，但值的嵌套层数不足" % ndims)
    if ndims <= 1:
        return [len(value)]
    if not value:
        return [0] * ndims
    shapes = [_checked_shape(item, ndims - 1, False) for item in value]
    first = shapes[0]
    for shape in shapes[1:]:
        if shape != first:
            raise ArgumentFormatError(
                "数组不是矩形：各分支的维度尺寸不一致（%r 与 %r）" % (first, shape))
    return [len(value)] + first


def flatten_for_ndims(value, ndims):
    """按维数展平数组值。

    `ndims` 为 1 时保留元素原样，元素可以是元组形式的簇值；维数大于 1 时逐层展开。
    """
    if ndims <= 1:
        if value is None:
            return []
        if isinstance(value, (list, tuple)):
            return list(value)
        return [value]
    out = []
    for item in value or ():
        out.extend(flatten_for_ndims(item, ndims - 1))
    return out


def array_shape(value, ndims):
    """按维数返回各维尺寸；维度不足时补 0。"""
    shape = []
    node = value
    for _ in range(ndims):
        if isinstance(node, (list, tuple)):
            shape.append(len(node))
            node = node[0] if node else None
        else:
            shape.append(0)
    return shape


def cluster_values(lvtype, value):
    """按簇类型取值序列，并校验字段个数与名字。

    Parameters
    ----------
    lvtype : LVCluster
        簇类型。
    value : object
        簇值：NamedTuple、dict、序列或 None（仅限空簇）。

    Returns
    -------
    list
        按字段顺序排列的字段值。

    Raises
    ------
    ArgumentFormatError
        值的字段个数与簇不符、缺少字段、出现未知字段名，或值类型不受支持。
    """
    fields = lvtype.fields
    names = [name for name, _ in fields]
    if value is None:
        if fields:
            raise ArgumentFormatError("簇有 %d 个字段，但值为 None" % len(fields))
        return []
    if isinstance(value, dict):
        missing = [name for name in names if name not in value]
        if missing:
            raise ArgumentFormatError("簇值缺少字段 %s" % ", ".join(missing))
        unknown = [key for key in value if key not in names]
        if unknown:
            raise ArgumentFormatError("簇值存在未知字段 %s" % ", ".join(sorted(unknown)))
        return [value[name] for name in names]
    if hasattr(value, "_fields"):
        if len(value._fields) != len(fields):
            raise ArgumentFormatError("簇有 %d 个字段，但值有 %d 个"
                                      % (len(fields), len(value._fields)))
        return [getattr(value, name) for name in value._fields]
    if isinstance(value, (list, tuple)):
        if len(value) != len(fields):
            raise ArgumentFormatError("簇有 %d 个字段，但提供了 %d 个值"
                                      % (len(fields), len(value)))
        return list(value)
    raise ArgumentFormatError("簇值不支持 %s" % type(value).__name__)


def cluster_field(value, index, name):
    """从簇值中取出第 index 个字段。"""
    if value is None:
        return None
    if isinstance(value, dict):
        if name in value:
            return value[name]
        keys = list(value.keys())
        return value[keys[index]] if index < len(keys) else None
    if hasattr(value, "_fields"):
        return getattr(value, value._fields[index])
    if isinstance(value, (list, tuple)):
        return value[index] if index < len(value) else None
    raise ArgumentFormatError("簇值不支持 %s" % type(value).__name__)


def variant_blob_bytes(value):
    """取变体值的内层 blob 字节；空值按空 variant blob 处理。

    Raises
    ------
    ArgumentFormatError
        值不是字节串，或字节串不是一个完整合法的 variant blob。
    """
    from . import blob as _blob

    if value is None:
        return datatypes.EMPTY_VARIANT_BLOB
    if isinstance(value, (bytes, bytearray)):
        raw = bytes(value)
        if not raw:
            return datatypes.EMPTY_VARIANT_BLOB
        if _blob.blob_size(raw, 0) != len(raw):
            raise ArgumentFormatError(
                "变体值的 %d 字节不是一个完整 variant blob" % len(raw))
        return raw
    raise ArgumentFormatError("变体值必须是 bytes，得到 %s" % type(value).__name__)


def _real_value(value, what):
    """把值规整为浮点数；不合法时抛 `ArgumentFormatError`。"""
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ArgumentFormatError("%s需要实数，得到 %s" % (what, type(value).__name__))
    return float(value)


def _sequence_value(value, what):
    """把值规整为列表；None 视作空，不可迭代值抛 `ArgumentFormatError`。"""
    if value is None:
        return []
    if isinstance(value, (bytes, bytearray, str)):
        raise ArgumentFormatError("%s需要序列，得到 %s" % (what, type(value).__name__))
    try:
        return list(value)
    except TypeError:
        raise ArgumentFormatError("%s需要序列，得到 %s" % (what, type(value).__name__))


def waveform_parts(value):
    """拆分波形值为 `(t0, dt, y, error, attributes)`。"""
    if hasattr(value, "_fields"):
        data = dict((n, getattr(value, n)) for n in value._fields)
    elif isinstance(value, dict):
        data = dict(value)
    elif isinstance(value, (list, tuple)):
        if len(value) < 2:
            raise ArgumentFormatError("波形序列至少需要 t0 与 dt 两个分量，得到 %d 个" % len(value))
        data = {"t0": value[0], "dt": value[1], "Y": value[2] if len(value) > 2 else []}
    else:
        raise ArgumentFormatError("波形值不支持 %s" % type(value).__name__)
    return (datatypes.timestamp_of(data.get("t0", 0)),
            _real_value(data.get("dt") or 0.0, "波形 dt"),
            _sequence_value(data.get("Y"), "波形采样值"),
            datatypes.error_of(data.get("error")),
            variant_blob_bytes(data.get("attributes")))


# ---------------------------------------------------------------------------
# 由 Python 值 / 注解推导 LabVIEW 类型
# ---------------------------------------------------------------------------

#: 布尔 / 字符串 / 数值族的默认推导结果，可被显式类型覆盖
DEFAULT_INT = I32
DEFAULT_FLOAT = DBL
DEFAULT_COMPLEX = CDB
DEFAULT_STRING = String

_BY_NAME = {
    "null": Null, "none": Null,
    "i8": I8, "i16": I16, "i32": I32, "i64": I64,
    "u8": U8, "u16": U16, "u32": U32, "u64": U64,
    "sgl": SGL, "single": SGL, "dbl": DBL, "double": DBL, "float": DEFAULT_FLOAT,
    "ext": EXT, "csg": CSG, "cdb": CDB, "cxt": CXT,
    "bool": Boolean, "boolean": Boolean,
    "str": String, "string": String,
    "path": Path, "picture": Picture, "pict": Picture,
    "variant": Variant, "refnum": Refnum,
    "timestamp": TimestampType, "waveform": None,
}


def infer(value, name=None):
    """按 Python 值推导 LabVIEW 类型。

    推导规则：`bool -> Boolean`、`int -> I32`、`float -> DBL`、`complex -> CDB`、
    `str -> String`、`bytes -> Variant`、NamedTuple/tuple/list/dict 按元素递归。

    Parameters
    ----------
    value : object
        待推导的值。
    name : str, optional
        结果类型自带的名字。

    Returns
    -------
    LVType
    """
    lvtype = _infer(value)
    if name:
        return lvtype.named(name)
    return lvtype


def _infer(value):
    if value is None:
        return Null
    if isinstance(value, bool):
        return Boolean
    if isinstance(value, int):
        return DEFAULT_INT
    if isinstance(value, float):
        return DEFAULT_FLOAT
    if isinstance(value, complex):
        return DEFAULT_COMPLEX
    if isinstance(value, str):
        return DEFAULT_STRING
    if isinstance(value, datatypes.LVTimestamp):
        return TimestampType
    if isinstance(value, _datetime.datetime):
        return TimestampType
    if isinstance(value, (bytes, bytearray)):
        return Variant
    if isinstance(value, datatypes.LVWaveform):
        return LVWaveform(_infer(value.Y[0]) if value.Y else DBL)
    if hasattr(value, "_fields"):
        annotations = getattr(type(value), "__annotations__", {}) or {}
        fields = []
        for fname in value._fields:
            fvalue = getattr(value, fname)
            ftype = resolve_annotation(annotations.get(fname)) or _infer(fvalue)
            fields.append((fname, ftype))
        return LVCluster(fields, py_type=type(value))
    if isinstance(value, dict):
        return LVCluster([(str(k), _infer(v)) for k, v in value.items()])
    if isinstance(value, (list, tuple)):
        return _infer_array(value)
    raise ArgumentFormatError("无法从 %s 推导 LabVIEW 类型" % type(value).__name__)


def _infer_array(value):
    """按嵌套层数推导数组类型，并校验各层尺寸一致。

    Raises
    ------
    ArgumentFormatError
        各分支的维度尺寸不一致（非矩形）。
    """
    ndims = 1
    node = value
    while node and isinstance(node[0], (list, tuple)):
        ndims += 1
        node = node[0]
    element = _infer(node[0]) if node else DEFAULT_FLOAT
    checked_array_shape(value, ndims)
    return LVArray(element, ndims)


def resolve_annotation(annotation):
    """把 Python 类型注解转换为 LabVIEW 类型；无法识别时返回 None。"""
    if annotation is None:
        return None
    if isinstance(annotation, LVType):
        return annotation
    if isinstance(annotation, str):
        return _resolve_text(annotation.strip())
    origin = getattr(annotation, "__origin__", None)
    if origin in (list, typing.List):
        args = getattr(annotation, "__args__", ())
        return LVArray(resolve_annotation(args[0]) if args else DEFAULT_FLOAT)
    if origin is tuple:
        args = getattr(annotation, "__args__", ())
        return LVCluster([("f%d" % i, resolve_annotation(a)) for i, a in enumerate(args)])
    if annotation is bool:
        return Boolean
    if annotation is int:
        return DEFAULT_INT
    if annotation is float:
        return DEFAULT_FLOAT
    if annotation is complex:
        return DEFAULT_COMPLEX
    if annotation is str:
        return DEFAULT_STRING
    if annotation is bytes:
        return Variant
    if hasattr(annotation, "_fields"):
        annotations = getattr(annotation, "__annotations__", {}) or {}
        return LVCluster(
            [(fname, resolve_annotation(annotations.get(fname)) or DEFAULT_FLOAT)
             for fname in annotation._fields],
            py_type=annotation,
        )
    return None


def _resolve_text(text):
    lowered = text.lower()
    if lowered in _BY_NAME and _BY_NAME[lowered] is not None:
        return _BY_NAME[lowered]
    if lowered.startswith("array"):
        inner = _annotation_arg(text)
        return LVArray(resolve_annotation(inner) if inner else DEFAULT_FLOAT)
    if lowered.startswith("cluster") or lowered.startswith("typing.tuple"):
        inner = _annotation_arg(text)
        if not inner:
            return LVCluster()
        parts = [p.strip() for p in inner.split(",") if p.strip()]
        fields = []
        for index, part in enumerate(parts):
            if ":" in part:
                fname, ftype = part.split(":", 1)
                fields.append((fname.strip(), resolve_annotation(ftype.strip()) or DEFAULT_FLOAT))
            else:
                fields.append(("f%d" % index, resolve_annotation(part) or DEFAULT_FLOAT))
        return LVCluster(fields)
    return None


def _annotation_arg(text):
    start = text.find("[")
    end = text.rfind("]")
    if start < 0 or end < 0:
        return None
    inner = text[start + 1:end].strip()
    return inner or None


def namedtuple_type(field_names, base_name="Cluster"):
    """按字段名构造 NamedTuple 类；字段名做标识符化处理并去重。"""
    cleaned = []
    used = set()
    for index, raw in enumerate(field_names):
        name = sanitize_field_name(raw, index)
        while name in used:
            name += "_"
        used.add(name)
        cleaned.append(name)
    return collections.namedtuple(base_name, cleaned, rename=True)


def sanitize_field_name(raw, index):
    """把 TD 中的字段名转换为合法且不以 `_` 开头的 Python 标识符。"""
    text = (raw or "").strip()
    if not text:
        return "field%d" % index
    out = []
    for ch in text:
        out.append(ch if (ch.isalnum() or ch == "_") else "_")
    name = "".join(out)
    if not name or name[0].isdigit():
        name = "f" + name
    if name.startswith("_"):
        name = "f" + name.lstrip("_")
    return name or ("field%d" % index)


def py_type_for(lvtype):
    """返回类型对应的 Python 值类型名，用于文档与错误信息。"""
    code = lvtype.type_code
    mapping = {
        TYPE_NULL: "None",
        TYPE_BOOLEAN: "bool",
        TYPE_STRING: "str",
        TYPE_PATH: "str",
        TYPE_PICTURE: "str",
        TYPE_ARRAY: "list",
        TYPE_CLUSTER: "NamedTuple",
        TYPE_VARIANT: "bytes",
        TYPE_WAVEFORM: "Waveform or Timestamp",
        TYPE_REFNUM: "int",
    }
    if code in mapping:
        return mapping[code]
    if code in ENUM_TYPE_CODES:
        return "int"
    if code in FIXED_DATA_SIZE:
        return "float" if code in (TYPE_SGL, TYPE_DBL, TYPE_EXT, TYPE_CSG, TYPE_CDB, TYPE_CXT) else "int"
    return "object"


__all__ = [
    "LVType", "LVNull", "LVNumeric", "LVBoolean", "LVRefnum", "LVString", "LVEnum",
    "LVArray", "LVCluster", "LVVariant", "LVTimestamp", "LVWaveform",
    "Null", "I8", "I16", "I32", "I64", "U8", "U16", "U32", "U64",
    "SGL", "DBL", "EXT", "CSG", "CDB", "CXT", "Boolean", "String", "Path",
    "Picture", "Variant", "Refnum", "TimestampType",
    "array_of", "cluster_of", "enum_of", "waveform_of", "numeric_of",
    "infer", "resolve_annotation", "namedtuple_type", "sanitize_field_name",
    "checked_array_shape",
    "py_type_for", "is_numeric_family", "flatten_array", "array_shape",
    "cluster_field", "cluster_values", "variant_blob_bytes", "waveform_parts", "flatten_for_ndims",
    "FIXED_DATA_SIZE", "NUMERIC_FORMAT", "ENUM_TYPE_CODES",
    "SUBTYPE_WAVEFORM", "SUBTYPE_TIMESTAMP",
]

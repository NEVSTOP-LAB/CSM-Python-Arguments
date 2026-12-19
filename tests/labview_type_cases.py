"""全类型的编解码用例表：Python 值 + 对应的 LabVIEW 常量写法。

供 HEXSTR 与 CSM API String 两种打包方式共用（两者都覆盖全部 44 个类型样本）；
SAFESTR 与 ERRSTR 的输入清单在各自主规格 `labview/specs/safestr_*.json`、
`errstr_*.json` 里，本表不涉及。

`lv_type` / `lv_value` 是 AIXML 里 `Constant` 的写法，供
`labview/gen_roundtrip_specs.py` 生成 LabVIEW 产出样本的规格；为 None 表示
AIXML 常量表达不了该类型（复数的 `Constant` 无法写出虚部、Picture / Refnum / 变体 /
空变体没有常量语法），只能在「Python 产 → LabVIEW 解」方向覆盖。

`key` 是两个方向、两处规格与实测基线的对齐键。
"""

from csm.arguments import lv_variant as v
from csm.arguments import datatypes as dt

#: `(key, lvtype, value, lv_type, lv_value)`
CASES = [
    # 定长数值
    ("i8", v.I8, -1, "int8", "-1"),
    ("i16", v.I16, 258, "int16", "258"),
    ("i32", v.I32, 1, "int32", "1"),
    ("i64", v.I64, -1, "int64", "-1"),
    ("u8", v.U8, 7, "uint8", "7"),
    ("u16", v.U16, 258, "uint16", "258"),
    ("u32", v.U32, 1, "uint32", "1"),
    ("u64", v.U64, 1, "uint64", "1"),
    ("sgl", v.SGL, 1.5, "single", "1.5"),
    ("dbl", v.DBL, -2.25, "double", "-2.25"),
    ("csg", v.CSG, complex(1.5, -2.5), None, None),
    ("cdb", v.CDB, complex(1.5, -2.5), None, None),
    # 标量
    ("bool", v.Boolean, True, "bool", "true"),
    ("bool_false", v.Boolean, False, "bool", "false"),
    ("string", v.String, "AB", "string", "AB"),
    ("string_empty", v.String, "", "string", ""),
    ("string_keyword", v.String, "a,b;c", "string", "a,b;c"),
    ("path", v.Path, "C:\\temp\\a.txt", "path", "C:\\temp\\a.txt"),
    ("picture", v.Picture, "AB", None, None),
    ("refnum", v.Refnum, 3, None, None),
    ("enum_u8", v.enum_of(["alpha", "beta", "gamma"], v.TYPE_ENUM_U8), 1,
     "uint8{alpha,beta,gamma}", "1"),
    ("enum_u16", v.enum_of(["alpha", "beta"], v.TYPE_ENUM_U16), 1,
     "uint16{alpha,beta}", "1"),
    ("enum_u32", v.enum_of(["alpha", "beta"], v.TYPE_ENUM_U32), 1,
     "uint32{alpha,beta}", "1"),
    ("enum_u64", v.enum_of(["alpha", "beta"], v.TYPE_ENUM_U64), 1,
     "uint64{alpha,beta}", "1"),
    ("timestamp", v.TimestampType, dt.LVTimestamp(0, 0), "timestamp", "0"),
    ("timestamp_frac", v.TimestampType, dt.LVTimestamp(1, 1 << 63), None, None),
    # 数组
    ("array_i32", v.array_of(v.I32), [1, 2, 3], "array{int32}", "[1,2,3]"),
    ("array_u8", v.array_of(v.U8), [1, 2, 3], "array{uint8}", "[1,2,3]"),
    ("array_bool", v.array_of(v.Boolean), [True, False], "array{bool}", "[true,false]"),
    ("array_string", v.array_of(v.String), ["a", "b"], "array{string}", "[a,b]"),
    ("array_dbl_2d", v.array_of(v.DBL, 2), [[1.0, 2.0], [3.0, 4.0]],
     "array.2{double}", "[[1,2],[3,4]]"),
    ("array_u8_3d", v.array_of(v.U8, 3), [[[1, 2]], [[3, 4]]],
     "array.3{uint8}", "[[[1,2]],[[3,4]]]"),
    ("array_empty", v.array_of(v.I32), [], "array{int32}", "[]"),
    ("array_cluster", v.array_of(v.cluster_of([("a", v.I32)])), [(1,), (2,)],
     "array{cluster{int32.a}}", "[[1],[2]]"),
    ("array_cluster_2d", v.array_of(v.cluster_of([("a", v.I32)]), 2), [[(1,), (2,)]],
     "array.2{cluster{int32.a}}", "[[[1],[2]]]"),
    # 簇
    ("cluster", v.cluster_of([("a", v.U8), ("b", v.String)]), (1, "x"),
     "cluster{uint8.a,string.b}", "[1,x]"),
    ("cluster_nested", v.cluster_of([("sub", v.cluster_of([("b", v.Boolean)]))]), ((True,),),
     "cluster{cluster{bool.b}.sub}", "[[true]]"),
    ("cluster_array2d", v.cluster_of([("m", v.array_of(v.DBL, 2))]), ([[1.0, 2.0]],),
     "cluster{array.2{double}.m}", "[[[1,2]]]"),
    ("error", v.cluster_of([("status", v.Boolean), ("code", v.I32), ("source", v.String)]),
     dt.LVError(True, -1, "boom"),
     "cluster{bool.status,int32.code,string.source}", "[true,-1,boom]"),
    ("error_ok", v.cluster_of([("status", v.Boolean), ("code", v.I32), ("source", v.String)]),
     dt.LVError(False, 0, ""),
     "cluster{bool.status,int32.code,string.source}", "[false,0,]"),
    # 其余
    ("null", v.Null, None, None, None),
    ("variant", v.Variant, dt.EMPTY_VARIANT_BLOB, None, None),
    ("waveform", v.waveform_of(), dt.LVWaveform(t0=dt.LVTimestamp(1, 0), dt=0.5, Y=[1.0, 2.0]),
     None, None),
]

#: `key -> (lvtype, value)`
BY_KEY = dict((item[0], (item[1], item[2])) for item in CASES)

#: AIXML 常量能表达的类型（两个方向都覆盖）
LABVIEW_EXPRESSIBLE = tuple(item[0] for item in CASES if item[3] is not None)

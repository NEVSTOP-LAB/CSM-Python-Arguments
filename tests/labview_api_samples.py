"""LabVIEW 实测样本：CSM API String 文本编解码。

探针 `labview/probe_api_string.vi`、`labview/probe_float_format.vi` 由
`labview/gen_call_probe.py` 生成，直接调用
`Data To API String Arguments.vi` 与 `Convert API String Arguments to Data(variant).vi`。
"""

#: `(类型键, 值, LabVIEW 输出的 API String)`
ENCODE_CASES = [
    ("bool", True, "TRUE"),
    ("bool", False, "FALSE"),
    ("int32", 42, "42"),
    ("uint8", 200, "200"),
    ("double", 1.5, "1.5"),
    ("string", "a,b;c", "a%2Cb%3Bc"),
    ("path", "C:\\temp\\a.txt", "C:\\temp\\a.txt"),
    ("array{int32}", [1, 2, 3], "[1,2,3]"),
    ("array.2{int32}", [[1, 2], [3, 4]], "[1,2;3,4]"),
    ("cluster{uint8.a,int32.b}", (1, 2), "{a:1;b:2}"),
    ("cluster{bool.status,int32.code,string.source}", (True, -1, "boom"),
     "{status:TRUE;code:-1;source:boom}"),
    ("uint8{alpha,beta,gamma}", 1, "beta"),
]

#: double 值的工程计数法输出
FLOAT_ENCODE_CASES = [
    (1.5, "1.5"),
    (0.1, "100m"),
    (0.3333333333333333, "333.333333m"),
    (100.0, "100"),
    (0.000001, "1u"),
    (0.0000001, "100n"),
    (1e20, "100E"),
    (1234567.89, "1.234568M"),
    (-2.5, "-2.5"),
    (1.0000005, "1.000001"),
]

#: `(输入文本, 类型键, LabVIEW 解码出的值)`
DECODE_CASES = [
    ("Off", "bool", False),
    ("0x1234", "int32", 4660),
    ("1.23k", "double", 1230.0),
    ("a%2Cb%3Bc", "string", "a,b;c"),
    ("[1,2,3]", "array{int32}", [1, 2, 3]),
    ("beta", "uint8{alpha,beta,gamma}", 1),
]

#: `Convert API String Arguments to Data` 输出的 variant blob：
#: `(输入文本, 类型键, blob 十六进制)`
DECODE_BLOBS = [
    ("Off", "bool",
     "26 00 80 00 00 00 00 01"
     "00 0C 40 21 07 42 6F 6F 6C 65 61 6E"
     "00 01 00 00 00 00 00 00 00"),
    ("0x1234", "int32",
     "26 00 80 00 00 00 00 01"
     "00 0D 40 08 00 07 4E 75 6D 65 72 69 63"
     "00 01 00 00 00 00 00 00 00 00 12 34 00 00 00 00"),
    ("1.23k", "double",
     "26 00 80 00 00 00 00 01"
     "00 0B 40 0A 00 05 46 6C 6F 61 74"
     "00 01 00 00 40 93 38 00 00 00 00 00 00 00 00 00"),
    ("a%2Cb%3Bc", "string",
     "26 00 80 00 00 00 00 01"
     "00 20 40 30 FF FF FF FF"
     "16 4F 72 69 67 69 6E 20 41 72 67 75 6D 65 6E 74 20 53 74 72 69 6E 67"
     "00"
     "00 01 00 00 00 00 00 05 61 2C 62 3B 63 00 00 00 00"),
]

#: 上表中各 blob 解码后期望的值
DECODE_BLOB_VALUES = {
    "bool": False,
    "int32": 4660,
    "double": 1230.0,
    "string": "a,b;c",
}

#: Enum 匹配顺序探针 `labview/probe_enum_match.vi` 使用的枚举项
ENUM_MATCH_ITEMS = ["A[B]", "Autumn", "Run(1)", "C++", "Plan Z"]

#: `(输入文本, LabVIEW 解码出的下标)`：完整匹配先于正则匹配
ENUM_MATCH_CASES = [
    ("Autumn", 1),
    ("aut", 1),
    ("A[B]", 0),
    ("Run(1)", 2),
    ("C++", 3),
    ("[CP]lan Z", 4),
    ("2", 2),
]

#: 上表各 blob 共用的部分：cookie、单条枚举记录、roots/links
_ENUM_BLOB_PREFIX = (
    "26 00 80 00 00 00 00 01"
    "00 25 00 15 00 05"
    "04 41 5B 42 5D 06 41 75 74 75 6D 6E 06 52 75 6E 28 31 29 03 43 2B 2B"
    "06 50 6C 61 6E 20 5A"
    "00 00 01 00"
)

#: `(输入文本, blob 十六进制)`：上表各用例的完整 variant blob
ENUM_MATCH_BLOBS = [
    (text, _ENUM_BLOB_PREFIX + " 00 %02X 00 00 00 00" % index)
    for text, index in ENUM_MATCH_CASES
]

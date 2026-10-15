"""LabVIEW 实测样本：CSM 参数编解码。

探针 `labview/interop/_backup/probe_csm_codec.vi`、`probe_csm_codec2.vi` 由
`labview/gen_call_probe.py` 生成，在 LabVIEW 2026 (64-bit) 上调用 CSM 库自身 VI 后读回。
"""

#: `CSM - Keywords.vi` 的 Keywords 输出
KEYWORDS = ["->|", "->", "-@", "-&", "<-", "\r", "\n", "\t", "//", ">>>>", ">>>", ">>", ";", ","]

#: `CSM - Keywords.vi` 的 Keywords (%Hex Format) 输出
KEYWORDS_PERCENT = ["%2D%3E%7C", "%2D%3E", "%2D%40", "%2D%26", "%3C%2D", "%0D", "%0A", "%09",
                    "%2F%2F", "%3E%3E%3E%3E", "%3E%3E%3E", "%3E%3E", "%3B", "%2C"]

#: `CSM - Argument Type.vi` 的实测输入输出
ARGUMENT_TYPES = [
    ("<SAFESTR>abc", "SAFESTR"),
    ("<SafeStr>a%2Cb", "SafeStr"),
    ("<HEXSTR>2600", "HEXSTR"),
    ("<ErrStr>[Error: 1]x", "ErrStr"),
    ("<safestr>a%2Cb", "safestr"),
    ("abc", ""),
    ("<>abc", ""),
    ("", ""),
]

#: `CSM - Make String Arguments Safe.vi`：`(输入, Ignore Argument Type, 输出)`
MAKE_STRING_ARGUMENTS_SAFE = [
    ("abc", False, "abc"),
    ("abc", True, "abc"),
    ("a,b;c", False, "<SafeStr>a%2Cb%3Bc"),
    ("a,b", True, "a%2Cb"),
    ("a->b", False, "<SafeStr>a%2D%3Eb"),
    ("->|->-@-&<-//;,>>>>>>", False,
     "<SafeStr>%2D%3E%7C%2D%3E%2D%40%2D%26%3C%2D%2F%2F%3B%2C%3E%3E%3E%3E%3E%3E"),
    ("a\r\nb", False, "<SafeStr>a%0D%0Ab"),
    ("a\tb", False, "<SafeStr>a%09b"),
    ("100%41", False, "100%2541"),
]

#: `CSM - Revert Arguments-Safe String.vi`：`(输入, Force Convert, 输出)`
REVERT_ARGUMENTS_SAFE_STRING = [
    ("<SAFESTR>a%2Cb%3Bc", False, "a,b;c"),
    ("a%2Cb%3Bc", False, "a%2Cb%3Bc"),
    ("a%2Cb%3Bc", True, "a,b;c"),
]

#: `CSM - Convert Error to Argument.vi`：`((status, code, source), 输出)`
ERROR_TO_ARGUMENT = [
    ((True, -1, "plain"), "<ErrStr>[Error: -1]plain"),
    ((True, 42, "a,b;c"), "<ErrStr>[Error: 42]a%2Cb%3Bc"),
    ((True, 42, "100%"), "<ErrStr>[Error: 42]100%25"),
    ((False, 1, "warning text"), "<ErrStr>[Warning: 1]warning text"),
    ((True, 7, "line1\r\nline2"), "<ErrStr>[Error: 7]line1%0D%0Aline2"),
    ((False, 0, "text"), ""),
    ((True, 0, ""), ""),
]

#: `CSM - Convert Data to HexStr.vi`：`(值, 类型, 输出)`
DATA_TO_HEXSTR = [
    (1, "int32", "ki32",
     "<HEXSTR>2600800000000001000B400300046B69333200000100000000000100000000"),
    ("AB", "string", "ks1",
     "<HEXSTR>2600800000000001000C4030FFFFFFFF036B73310001000000000002414200000000"),
    ([1, 2, 3], "array{int32}", "kar",
     "<HEXSTR>26008000000000020005000300001040400001FFFFFFFF0000036B6172"
     "000100010000000300000001000000020000000300000000"),
]

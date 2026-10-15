"""LabVIEW 实测样本：ERRSTR（错误参数）。

按打包方式成套：本模块是 ERRSTR 的全部实测基线。探针 `labview/interop/_backup/probe_errstr.vi`、
`probe_errstr_detail.vi`、`probe_errstr_marker.vi`、`probe_errstr_bytes.vi`、
`probe_errstr_roundtrip.vi` 由 `labview/gen_call_probe.py` 与
`labview/gen_roundtrip_specs.py` 生成，在 LabVIEW 2026 (64-bit) 上调用 CSM 库自身 VI
后读回。`ARGUMENT_TO_ERROR_BYTES` 的样本由展平后的错误簇字节还原，见
`labview/README.md`。
"""

#: `CSM - Convert Error to Argument.vi`：`((status, code, source), Argument)`
ERROR_TO_ARGUMENT = [
    ((True, -1, "plain"), "<ErrStr>[Error: -1]plain"),
    ((True, 42, "a,b;c"), "<ErrStr>[Error: 42]a%2Cb%3Bc"),
    ((True, 42, "100%"), "<ErrStr>[Error: 42]100%25"),
    ((False, 1, "warning text"), "<ErrStr>[Warning: 1]warning text"),
    ((True, 7, "line1\r\nline2"), "<ErrStr>[Error: 7]line1%0D%0Aline2"),
    ((False, 0, "text"), ""),
    ((True, 0, ""), ""),
    ((True, 0, "source"), ""),
    ((False, -2, "neg warning"), "<ErrStr>[Warning: -2]neg warning"),
    ((True, -2147483648, "min"), "<ErrStr>[Error: -2147483648]min"),
    ((True, 2147483647, "max"), "<ErrStr>[Error: 2147483647]max"),
    ((True, 1, ""), "<ErrStr>[Error: 1]"),
    ((True, 1, "<>"), "<ErrStr>[Error: 1]<>"),
    ((True, 1, "a->b"), "<ErrStr>[Error: 1]a%2D%3Eb"),
    ((True, 1, "a\tb"), "<ErrStr>[Error: 1]a%09b"),
    ((True, 1, "中文"), "<ErrStr>[Error: 1]中文"),
    ((True, 1, "[Error: 5]text"), "<ErrStr>[Error: 1][Error: 5]text"),
    ((True, 1, "a;b"), "<ErrStr>[Error: 1]a%3Bb"),
    ((True, 1, "C:\\path\\x"), "<ErrStr>[Error: 1]C:\\path\\x"),
    ((True, 1, "\"quoted text\""), "<ErrStr>[Error: 1]\"quoted text\""),
    ((True, 1, ">>>>"), "<ErrStr>[Error: 1]%3E%3E%3E%3E"),
    ((True, 3, ""), "<ErrStr>[Error: 3]"),
]

#: `CSM - Convert Argument to Error.vi`：`(Argument, (status, code, source))`
ARGUMENT_TO_ERROR = [
    ("<ErrStr>[Error: -1]plain", (True, -1, "plain")),
    ("<ErrStr>[Warning: 42]warn", (False, 42, "warn")),
    ("<ErrStr>[Error: 0]x", (True, 0, "x")),
    ("", (False, 0, "")),
    ("plain text", (True, 0, "plain text")),
    ("<ErrStr>[error: 5]lower", (True, 5, "lower")),
    ("<errstr>[Error: -1]a%2Cb", (True, -1, "a,b")),
    ("<ErrStr>[Error: 5]", (True, 5, "")),
    ("<ErrStr>[Error:5]no space", (True, 5, "no space")),
    ("<ErrStr>[Error: abc]x", (True, 0, "[Error: abc]x")),
    ("<ErrStr>[Error: 5]100%25", (True, 5, "100%")),
    ("<HEXSTR>2600", (True, 0, "<HEXSTR>2600")),
    ("<ErrStr>[Error: 1][inner]rest", (True, 1, "[inner]rest")),
    ("<ErrStr>[Warning: -7]neg", (False, -7, "neg")),
    ("<ErrStr>[Error: 2147483647]big", (True, 2147483647, "big")),
    ("<ErrStr>[Error: 2147483648]overflow", (True, 2147483647, "overflow")),
    ("[Error: 5]no marker", (True, 5, "no marker")),
    ("<ErrStr>[Error: 1]a%2D%3Eb", (True, 1, "a->b")),
    ("<ErrStr>[Error: 1]a%09b", (True, 1, "a\tb")),
    ("<HEXSTR>[Error: 1]x", (True, 0, "<HEXSTR>[Error: 1]x")),
    ("<SAFESTR>[Error: 1]x", (True, 0, "[Error: 1]x")),
    ("<Anything>[Error: 1]x", (True, 0, "<Anything>[Error: 1]x")),
    ("<ErrStr>xx[Error: 5]y", (True, 0, "xx[Error: 5]y")),
    ("xx[Error: 5]y", (True, 0, "xx[Error: 5]y")),
    ("<ErrStr[Error: 5]y", (True, 0, "<ErrStr[Error: 5]y")),
    ("<ErrStr>[Error: 5y", (True, 0, "[Error: 5y")),
    ("<ErrStr>\r\n[Error: 5]y", (True, 5, "y")),
    ("<ErrStr>[[Error: 5]]y", (True, 0, "[[Error: 5]]y")),
    ("<ErrStr>[Error: -0]y", (True, 0, "y")),
    ("<ErrStr>[Error: -2147483649]y", (True, -2147483648, "y")),
    ("<ErrStr>[: 5]y", (True, 0, "[: 5]y")),
    ("<ErrStr>[Err:or: 5]y", (True, 0, "[Err:or: 5]y")),
    ("<ErrStr>[Error: 5 ]y", (True, 0, "[Error: 5 ]y")),
    ("<ErrStr>[Error:   5]y", (True, 5, "y")),
    ("<ErrStr>[Error 5]y", (True, 0, "[Error 5]y")),
    ("<errstr>plain text", (True, 0, "plain text")),
    ("<ErrStr>[WARNING: 1]w", (False, 1, "w")),
]

#: `CSM - Convert Argument to Error.vi`：`(Argument, (status, code, source))`
ARGUMENT_TO_ERROR_BYTES = [
    ("<ErrStr>[Error: 1]a%41b", (True, 1, "a%41b")),
    ("<ErrStr>[Error: 1]a%20b", (True, 1, "a%20b")),
    ("<ErrStr>[Error: 1]a%2cb", (True, 1, "a%2cb")),
    ("<ErrStr>[Error: 1]a%C3%A9b", (True, 1, "a%C3%A9b")),
    ("<ErrStr>[Error: 1]a%0D%0Ab", (True, 1, "a\r\nb")),
    ("<ErrStr>[Error: 1]a%252Cb", (True, 1, "a%2Cb")),
    ("<ErrStr>[Error: 1]", (True, 1, "")),
    ("<ErrStr>[warning: 3]w", (False, 3, "w")),
    ("<ErrStr>[ERROR: 3]e", (True, 3, "e")),
    ("<ErrStr>[Notice: 3]n", (True, 3, "n")),
    ("<ErrStr>[ Error : 3 ]s", (True, 0, "[ Error : 3 ]s")),
    ("<ErrStr>[Error: +3]p", (True, 3, "p")),
    ("<ErrStr>", (True, 0, "")),
    ("   ", (False, 0, "")),
]

#: Python 编码 → LabVIEW 解析：
#: `((status, code, source), Python 写出的错误参数, LabVIEW 解析出的错误簇)`
ARGUMENT_FROM_PYTHON = [
    ((True, -1, "plain"), "<ErrStr>[Error: -1]plain", (True, -1, "plain")),
    ((True, 42, "a,b;c"), "<ErrStr>[Error: 42]a%2Cb%3Bc", (True, 42, "a,b;c")),
    ((True, 42, "100%"), "<ErrStr>[Error: 42]100%25", (True, 42, "100%")),
    ((False, 1, "warning text"), "<ErrStr>[Warning: 1]warning text", (False, 1, "warning text")),
    ((True, 7, "line1\r\nline2"), "<ErrStr>[Error: 7]line1%0D%0Aline2", (True, 7, "line1\r\nline2")),
    ((False, 0, "text"), "", (False, 0, "")),
    ((True, 0, ""), "", (False, 0, "")),
    ((True, 0, "source"), "", (False, 0, "")),
    ((False, -2, "neg warning"), "<ErrStr>[Warning: -2]neg warning", (False, -2, "neg warning")),
    ((True, -2147483648, "min"), "<ErrStr>[Error: -2147483648]min", (True, -2147483648, "min")),
    ((True, 2147483647, "max"), "<ErrStr>[Error: 2147483647]max", (True, 2147483647, "max")),
    ((True, 1, ""), "<ErrStr>[Error: 1]", (True, 1, "")),
    ((True, 1, "<>"), "<ErrStr>[Error: 1]<>", (True, 1, "<>")),
    ((True, 1, "a->b"), "<ErrStr>[Error: 1]a%2D%3Eb", (True, 1, "a->b")),
    ((True, 1, "a\tb"), "<ErrStr>[Error: 1]a%09b", (True, 1, "a\tb")),
    ((True, 1, "[Error: 5]text"), "<ErrStr>[Error: 1][Error: 5]text", (True, 1, "[Error: 5]text")),
    ((True, 1, "a;b"), "<ErrStr>[Error: 1]a%3Bb", (True, 1, "a;b")),
    ((True, 1, "C:\\path\\x"), "<ErrStr>[Error: 1]C:\\path\\x", (True, 1, "C:\\path\\x")),
    ((True, 1, "\"quoted text\""), "<ErrStr>[Error: 1]\"quoted text\"", (True, 1, "\"quoted text\"")),
    ((True, 1, ">>>>"), "<ErrStr>[Error: 1]%3E%3E%3E%3E", (True, 1, ">>>>")),
    ((True, 3, ""), "<ErrStr>[Error: 3]", (True, 3, "")),
]

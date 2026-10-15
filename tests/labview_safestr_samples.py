"""LabVIEW 实测样本：SAFESTR（安全字符串参数）。

按打包方式成套：本模块是 SAFESTR 的全部实测基线。探针 `labview/interop/_backup/probe_safestr.vi`、
`probe_safestr_detail.vi`、`probe_safestr_bytes.vi`、`probe_safestr_roundtrip.vi`
由 `labview/gen_call_probe.py` 与 `labview/gen_roundtrip_specs.py` 生成，
在 LabVIEW 2026 (64-bit) 上调用 CSM 库自身 VI 后读回。`REVERT_BYTES` 与
`REVERT_ARGUMENTS_SAFE_STRING` 中的换行、制表符样本以字节形式读回，见
`labview/README.md`。
"""

#: `CSM - Make String Arguments Safe.vi`：`(Argument String, Ignore Argument Type, Safe Argument String)`
MAKE_STRING_ARGUMENTS_SAFE = [
    ("", False, ""),
    ("abc", False, "abc"),
    ("a,b;c", False, "<SafeStr>a%2Cb%3Bc"),
    ("->|->-@-&<-//;,>>>>>>", False, "<SafeStr>%2D%3E%7C%2D%3E%2D%40%2D%26%3C%2D%2F%2F%3B%2C%3E%3E%3E%3E%3E%3E"),
    (">>>>", False, "<SafeStr>%3E%3E%3E%3E"),
    (">>", False, "<SafeStr>%3E%3E"),
    (">>>", False, "<SafeStr>%3E%3E%3E"),
    ("<-", False, "<SafeStr>%3C%2D"),
    ("//", False, "<SafeStr>%2F%2F"),
    ("a\rb", False, "<SafeStr>a%0Db"),
    ("a\nb", False, "<SafeStr>a%0Ab"),
    ("a\r\nb", False, "<SafeStr>a%0D%0Ab"),
    ("a\tb", False, "<SafeStr>a%09b"),
    ("100%41", False, "100%2541"),
    ("50%->", False, "<SafeStr>50%25%2D%3E"),
    ("C:\\temp\\a.txt", False, "C:\\temp\\a.txt"),
    ("C:\\data,1\\a;b.txt", False, "<SafeStr>C:\\data%2C1\\a%3Bb.txt"),
    ("Tag Name", False, "Tag Name"),
    ("Tag->Name", False, "<SafeStr>Tag%2D%3EName"),
    ("GPIB0::1::INSTR", False, "GPIB0::1::INSTR"),
    ("TCPIP0::192.168.1.1::INSTR", False, "TCPIP0::192.168.1.1::INSTR"),
    ("中文,测试", False, "<SafeStr>中文%2C测试"),
    ("<SafeStr>a%2Cb", False, "<SafeStr>a%252Cb"),
    ("abc", True, "abc"),
    ("a,b;c", True, "a%2Cb%3Bc"),
    ("100%", True, "100%25"),
    ("%41", False, "%2541"),
    ("中%2C文", False, "中%252C文"),
    ("a\rb", True, "a%0Db"),
]

#: `CSM - Revert Arguments-Safe String.vi`：`(Safe Argument String, Force Convert, Origin Argument String)`
REVERT_ARGUMENTS_SAFE_STRING = [
    ("<SAFESTR>a%2Cb%3Bc", False, "a,b;c"),
    ("<SafeStr>a%2Cb%3Bc", False, "a,b;c"),
    ("<safestr>a%2Cb%3Bc", False, "a,b;c"),
    ("a%2Cb%3Bc", False, "a%2Cb%3Bc"),
    ("a%2Cb%3Bc", True, "a,b;c"),
    ("<SAFESTR>", False, ""),
    ("<SAFESTR>abc", False, "abc"),
    ("<SAFESTR>%2D%3E%7C%2D%3E%2D%40%2D%26%3C%2D%2F%2F%3B%2C%3E%3E%3E%3E%3E%3E", False, "->|->-@-&<-//;,>>>>>>"),
    ("<SAFESTR>100%25", False, "100%"),
    ("<SAFESTR>%E4%B8%AD%E6%96%87%2C%E6%B5%8B%E8%AF%95", False, "%E4%B8%AD%E6%96%87,%E6%B5%8B%E8%AF%95"),
    ("<HEXSTR>2600", False, "<HEXSTR>2600"),
    ("<>abc", False, "<>abc"),
    ("<SAFESTR>a%zzb", False, "a%zzb"),
    ("<SAFESTR>a%2", False, "a%2"),
    ("<SAFESTR>%2D%3E%7C", True, "->|"),
    ("<SAFESTR>%41", False, "%41"),
    ("<SAFESTR>%41", True, "%41"),
    ("%41", True, "%41"),
    ("<SAFESTR>%7E", False, "%7E"),
    ("<SAFESTR>a%20b", False, "a%20b"),
    ("<SAFESTR>%80", False, "%80"),
    ("<SAFESTR>%C3%A9", False, "%C3%A9"),
    ("<SAFESTR>%E4%B8%AD", False, "%E4%B8%AD"),
    ("<SAFESTR>%2c", False, "%2c"),
    ("<SAFESTR>%252C", False, "%2C"),
    ("<SAFESTR>%25%41", False, "%%41"),
    ("<SAFESTR>%00", False, "%00"),
    ("<SAFESTR>%0D%0A", False, "\r\n"),
    ("<SAFESTR>a%5Cb", False, "a%5Cb"),
    ("<SAFESTR>%2C%E4%B8%AD%3B", False, ",%E4%B8%AD;"),
    ("<SAFESTR>%2F%2F", False, "//"),
    ("<SAFESTR>%3E%3E%3E%3E", False, ">>>>"),
    ("<SAFESTR><SAFESTR>abc", False, "<SAFESTR>abc"),
    ("<SafeStr>abc<SafeStr>", False, "abc<SafeStr>"),
    (" <SAFESTR>%2C", False, " <SAFESTR>%2C"),
    ("<SafeStr>中文%2C测试", False, "中文,测试"),
]

#: `CSM - Revert Arguments-Safe String.vi` 的还原结果字节：`(输入, 结果字符串)`
REVERT_BYTES = [
    ("<SAFESTR>x%0D%0Ay", "x\r\ny"),
    ("<SAFESTR>x%0Dy", "x\ry"),
    ("<SAFESTR>x%09y", "x\ty"),
    ("<SAFESTR>x%41y", "x%41y"),
    ("<SAFESTR>x%25y", "x%y"),
    ("<SAFESTR>x%C3%A9y", "x%C3%A9y"),
]

#: Python 编码 → LabVIEW 还原：
#: `(原始文本, Ignore Argument Type, Python 写出的安全串, LabVIEW 还原结果)`
REVERT_FROM_PYTHON = [
    ("", False, "", ""),
    ("abc", False, "abc", "abc"),
    ("a,b;c", False, "<SafeStr>a%2Cb%3Bc", "a,b;c"),
    ("->|->-@-&<-//;,>>>>>>", False, "<SafeStr>%2D%3E%7C%2D%3E%2D%40%2D%26%3C%2D%2F%2F%3B%2C%3E%3E%3E%3E%3E%3E", "->|->-@-&<-//;,>>>>>>"),
    (">>>>", False, "<SafeStr>%3E%3E%3E%3E", ">>>>"),
    (">>", False, "<SafeStr>%3E%3E", ">>"),
    (">>>", False, "<SafeStr>%3E%3E%3E", ">>>"),
    ("<-", False, "<SafeStr>%3C%2D", "<-"),
    ("//", False, "<SafeStr>%2F%2F", "//"),
    ("a\rb", False, "<SafeStr>a%0Db", "a\rb"),
    ("a\nb", False, "<SafeStr>a%0Ab", "a\nb"),
    ("a\r\nb", False, "<SafeStr>a%0D%0Ab", "a\r\nb"),
    ("a\tb", False, "<SafeStr>a%09b", "a\tb"),
    ("100%41", False, "100%2541", "100%41"),
    ("50%->", False, "<SafeStr>50%25%2D%3E", "50%->"),
    ("C:\\temp\\a.txt", False, "C:\\temp\\a.txt", "C:\\temp\\a.txt"),
    ("C:\\data,1\\a;b.txt", False, "<SafeStr>C:\\data%2C1\\a%3Bb.txt", "C:\\data,1\\a;b.txt"),
    ("Tag Name", False, "Tag Name", "Tag Name"),
    ("Tag->Name", False, "<SafeStr>Tag%2D%3EName", "Tag->Name"),
    ("GPIB0::1::INSTR", False, "GPIB0::1::INSTR", "GPIB0::1::INSTR"),
    ("TCPIP0::192.168.1.1::INSTR", False, "TCPIP0::192.168.1.1::INSTR", "TCPIP0::192.168.1.1::INSTR"),
    ("<SafeStr>a%2Cb", False, "<SafeStr>a%252Cb", "a%2Cb"),
    ("abc", True, "abc", "abc"),
    ("a,b;c", True, "a%2Cb%3Bc", "a,b;c"),
    ("100%", True, "100%25", "100%"),
]

# LabVIEW 实测样本

探针 VI（`labview/interop/_backup/probe_core.vi`、`probe_wf2.vi` 等，全部归档在 `labview/interop/_backup/`）
由 `labview/gen_probe.py` 生成，在 LabVIEW 2026 (64-bit) 上运行后读回的十六进制字符串。测试用这些样本做回归基线。

- `blob`：`Flatten To String` 作用在 variant 上的完整 blob（CSM HEXSTR 的载荷）
- `data`：`Variant To Flattened String` 的数据区，与 blob 的数据区一致
- `td`：`Variant To Flattened String` 的类型描述符（独立形式）

## 目录结构

| 路径 | 内容 |
| --- | --- |
| `README.md` | 本文件：LabVIEW 侧的实测样本与结论 |
| `labview.lvproj` | 工程：引用四个方案的 lvlib，`My Computer` 下带 `labview` 磁盘文件夹 |
| `gen_probe.py` / `gen_call_probe.py` / `gen_roundtrip_specs.py` | 探针与规格生成脚本 |
| `specs/` | 用例规格（输入与期望输出） |
| `interop/probes/` | 生成的探针 `.xml`，不纳入版本管理 |
| `interop/_backup/` | 归档的探针 VI（本文件里实测样本的来源） |
| `interop/<方案>/` | 互检矩阵的用例 VI，名字形如 `<方案>_<数据类型>.vi` |
| `interop/gen_matrix_vies.py` / `run_matrix_vies.py` / `check.py` / `bridge_install.py` | 矩阵的生成器、Runner、判定入口、桥子 VI 安装 |
| `interop/spec/` | 规格驱动的两张互检 VI 与 `py_harness.py` |
| `templates/` | 两个 Python 桥子 VI 与两张模板 VI（桥子 VI 的唯一源） |

## core

| key | LabVIEW 值 | blob | data | td |
| --- | --- | --- | --- | --- |
| i8 | int8 -1，名 `ki8n` | `2600800000000001000B400100046B69386E0000010000FF00000000` | `FF` | `000A4001046B69386E00` |
| i16 | int16 258，名 `ki16` | `2600800000000001000B400200046B6931360000010000010200000000` | `0102` | `000A4002046B69313600` |
| i32 | int32 1，名 `ki32` | `2600800000000001000B400300046B69333200000100000000000100000000` | `00000001` | `000A4003046B69333200` |
| i64 | int64 1，名 `ki64` | `2600800000000001000B400400046B6936340000010000000000000000000100000000` | `0000000000000001` | `000A4004046B69363400` |
| u8 | uint8 7，名 `ku8` | `26008000000000010009400500036B7538000100000700000000` | `07` | `00084005036B7538` |
| u16 | uint16 258，名 `ku16` | `2600800000000001000B400600046B7531360000010000010200000000` | `0102` | `000A4006046B75313600` |
| u32 | uint32 1，名 `ku32` | `2600800000000001000B400700046B75333200000100000000000100000000` | `00000001` | `000A4007046B75333200` |
| u64 | uint64 1，名 `ku64` | `2600800000000001000B400800046B7536340000010000000000000000000100000000` | `0000000000000001` | `000A4008046B75363400` |
| sgl | single 1.5，名 `ksgl` | `2600800000000001000B400900046B73676C00000100003FC0000000000000` | `3FC00000` | `000A4009046B73676C00` |
| dbl | double 1.5，名 `kdbl` | `2600800000000001000B400A00046B64626C00000100003FF800000000000000000000` | `3FF8000000000000` | `000A400A046B64626C00` |
| bool | bool true，名 `kb1` | `260080000000000100084021036B6231000100000100000000` | `01` | `00084021036B6231` |
| str | string "AB"，名 `ks1` | `2600800000000001000C4030FFFFFFFF036B73310001000000000002414200000000` | `000000024142` | `000C4030FFFFFFFF036B7331` |
| path | path `C:\temp\a.txt`，名 `kpa` | `2600800000000001000C4032FFFFFFFF036B70610001000050544830000000110000000301430474656D7005612E74787400000000` | `50544830000000110000000301430474656D7005612E747874` | `000C4032FFFFFFFF036B7061` |
| enum | `uint8{alpha,beta,gamma}` = 1，名 `kemu` | `2600800000000001001F4015000305616C70686104626574610567616D6D610000046B656D7500000100000100000000` | `01` | `001E4015000305616C70686104626574610567616D6D6100046B656D7500` |
| ar | `array{int32}` = [1,2,3]，名 `kar` | `26008000000000020005000300001040400001FFFFFFFF0000036B6172000100010000000300000001000000020000000300000000` | `00000003000000010000000200000003` | `001240400001FFFFFFFF00040003036B6172` |
| aru8 | `array{uint8}` = [1,2,3]，名 `karu8` | `26008000000000020005000500001240400001FFFFFFFF0000056B61727538000100010000000301020300000000` | `00000003010203` | `001440400001FFFFFFFF00040005056B61727538` |
| arb | `array{bool}` = [true,false]，名 `karb` | `260080000000000200040021001240400001FFFFFFFF0000046B617262000001000100000002010000000000` | `000000020100` | `001440400001FFFFFFFF00040021046B61726200` |
| ars | `array{string}` = [`"AB"`,`"CD"`]，名 `kars` | `260080000000000200080030FFFFFFFF001240400001FFFFFFFF0000046B6172730000010001000000020000000422414222000000042243442200000000` | `0000000200000004224142220000000422434422` | `001840400001FFFFFFFF00080030FFFFFFFF046B61727300` |
| ar2d | `array.2{int32}` = [[1,2],[3,4]] | `26008000000000020005000300001000400002FFFFFFFFFFFFFFFF00000001000100000002000000020000000100000002000000030000000400000000` | `000000020000000200000001000000020000000300000004` | `001200400002FFFFFFFFFFFFFFFF00040003` |
| clu8 | `cluster{uint8.a,int32.b}` = [1,2]，名 `kclu8` | `2600800000000003000740050001610007400300016200104050000200000001056B636C753800010002010000000200000000` | `0100000002` | `001840500002000640050161000640030162056B636C7538` |
| clst | `cluster{string.s,int32.n}` = ["AB",1]，名 `kclst` | `2600800000000003000A4030FFFFFFFF01730007400300016E00104050000200000001056B636C73740001000200000004224142220000000100000000` | `000000042241422200000001` | `001C40500002000A4030FFFFFFFF01730006400301 6E056B636C7374` |
| err | `cluster{bool.status,int32.code,string.source}` = [true,-1,"src"]，名 `kerr` | `2600800000000004000C40210673746174757300000B40030004636F64650000104030FFFFFFFF06736F7572636500001240500003000000010002046B657272000001000301FFFFFFFF00000005227372632200000000` | `01FFFFFFFF000000052273726322` | `003240500003000C40210673746174757300000A400304636F64650000104030FFFFFFFF06736F7572636500046B65727200` |
| ts | timestamp 0，名 `kts` | `2600800000000001000A40540006036B747300010000` + 16 字节 0 + `00000000` | 16 字节 0 | `00204054000600160050000400040003000400030004000300040003036B7473` |

`and wf`（`Build Waveform(t0=To Time Stamp(1.5), dt=0.5, Y=[1.5,2.5])`）：

- data（73 字节）：`00000000000000018000000000000000` + `3FE0000000000000` + `00000002` + `3FF8000000000000` + `4004000000000000` + `000000000000000000` + `260080000000000100040000000100000000000000`
- blob（95 字节）：`26008000` + `00000001` + `00060054 0003` + `00010000` + data + `00000000`
- td（独立）：`008600540003008000500005` + 时间戳 TD + `0008400A02647400` + `001040400001FFFFFFFF0004000A0159` + 错误簇 TD + `001040530A6174747269627574657300`

实测结论：

- Timestamp 为类型码 `0x54`、子类型 `0x0006`，数据区 16 字节（大端 i64 秒 + 大端 u64 小数），独立 TD 内含 4 个 I32 的簇 TD，blob 记录不含该内层 TD。
- Waveform 为类型码 `0x54`、子类型 `0x0003`，数据区为 `t0(16) + dt(8) + Y(i32 计数 + 元素) + error(9) + attributes(内层 variant blob)`。
- blob 记录中的数值族（类型码 `0x01..0x1F`）在 `type_specific` 之后插入 1 个 `00` 字节，size 相应 +1。
- 容器在 blob 记录中把内联子 TD 换成 `u16` 子记录索引。

## CSM 参数编解码

探针 `labview/interop/_backup/probe_csm_codec.vi`、`probe_csm_codec2.vi` 由 `labview/gen_call_probe.py`
生成，在 LabVIEW 2026 (64-bit) 上直接调用 CSM 库自身 VI。

### `CSM - Keywords.vi`

| Keywords | Keywords (%Hex Format) |
| --- | --- |
| `->\|` `->` `-@` `-&` `<-` `\r` `\n` `\t` `//` `>>>>` `>>>` `>>` `;` `,` | `%2D%3E%7C` `%2D%3E` `%2D%40` `%2D%26` `%3C%2D` `%0D` `%0A` `%09` `%2F%2F` `%3E%3E%3E%3E` `%3E%3E%3E` `%3E%3E` `%3B` `%2C` |

### `CSM - Argument Type.vi`

返回标记原文，保留大小写；无标记或 `<>` 返回空串。

| Arguments | Argument Type |
| --- | --- |
| `<SAFESTR>abc` | `SAFESTR` |
| `<SafeStr>a%2Cb` | `SafeStr` |
| `<HEXSTR>2600` | `HEXSTR` |
| `<ErrStr>[Error: 1]x` | `ErrStr` |
| `<safestr>a%2Cb` | `safestr` |
| `abc` / `<>abc` / 空串 | 空串 |

### `CSM - Make String Arguments Safe.vi`

| Argument String | Ignore Argument Type | Safe Argument String |
| --- | --- | --- |
| `abc` | F | `abc` |
| `abc` | T | `abc` |
| `a,b;c` | F | `<SafeStr>a%2Cb%3Bc` |
| `a,b` | T | `a%2Cb` |
| `a->b` | F | `<SafeStr>a%2D%3Eb` |
| `->\|->-@-&<-\/\/;,>>>>>>` | F | `<SafeStr>%2D%3E%7C%2D%3E%2D%40%2D%26%3C%2D%2F%2F%3B%2C%3E%3E%3E%3E%3E%3E` |
| `a\r\nb` | F | `<SafeStr>a%0D%0Ab` |
| `a\tb` | F | `<SafeStr>a%09b` |
| `100%41` | F | `100%2541` |

结论：仅在实际发生关键字替换时添加 `<SafeStr>` 标记；`%` 先转义为 `%25` 且不算关键字。

### `CSM - Revert Arguments-Safe String.vi`

| Safe Argument String | Force Convert | Origin Argument String |
| --- | --- | --- |
| `<SAFESTR>a%2Cb%3Bc` | F | `a,b;c` |
| `a%2Cb%3Bc` | F | `a%2Cb%3Bc` |
| `a%2Cb%3Bc` | T | `a,b;c` |

结论：类型标记比较不区分大小写。

### `CSM - Convert Error to Argument.vi`

| Error | Argument |
| --- | --- |
| `{true, -1, plain}` | `<ErrStr>[Error: -1]plain` |
| `{true, 42, a,b;c}` | `<ErrStr>[Error: 42]a%2Cb%3Bc` |
| `{true, 42, 100%}` | `<ErrStr>[Error: 42]100%25` |
| `{false, 1, warning text}` | `<ErrStr>[Warning: 1]warning text` |
| `{true, 7, line1\r\nline2}` | `<ErrStr>[Error: 7]line1%0D%0Aline2` |
| `{false, 0, text}` / `{true, 0, ""}` | 空串 |

结论：描述部分按 SAFESTR 规则转义但不加 `<SafeStr>` 标记；`code` 为 0 时整体为空串。

### `CSM - Convert Data to HexStr.vi` / `CSM - Convert HexStr to Data.vi`

| 值 | HEX String |
| --- | --- |
| `int32 1`（名 `ki32`） | `<HEXSTR>2600800000000001000B400300046B69333200000100000000000100000000` |
| `string "AB"`（名 `ks1`） | `<HEXSTR>2600800000000001000C4030FFFFFFFF036B73310001000000000002414200000000` |
| `array{int32}[1,2,3]`（名 `kar`） | `<HEXSTR>26008000000000020005000300001040400001FFFFFFFF0000036B6172000100010000000300000001000000020000000300000000` |

`Convert HexStr to Data` 对上表中的十六进制串解码后再 `Flatten To String`，得到完全相同的字节。

## CSM API String

探针 `labview/interop/_backup/probe_api_string.vi` 调用 `Data To API String Arguments.vi` 与
`Convert API String Arguments to Data(variant).vi`。

### 编码

| 类型 | 值 | 输出 |
| --- | --- | --- |
| bool | true | `TRUE` |
| bool | false | `FALSE` |
| int32 | 42 | `42` |
| uint8 | 200 | `200` |
| double | 1.5 | `1.5` |
| string | `a,b;c` | `a%2Cb%3Bc` |
| path | `C:\temp\a.txt` | `C:\temp\a.txt` |
| array{int32} | [1,2,3] | `[1,2,3]` |
| array.2{int32} | [[1,2],[3,4]] | `[1,2;3,4]` |
| cluster{uint8.a,int32.b} | (1,2) | `{a:1;b:2}` |
| cluster{bool.status,int32.code,string.source} | (true,-1,boom) | `{status:TRUE;code:-1;source:boom}` |
| uint8{alpha,beta,gamma} | 1 | `beta` |
| timestamp | — | `2026-09-18T15:35:04.713Z` |

结论：Boolean 编码为 `TRUE` / `FALSE`；String 系列转义但不加 `<SafeStr>` 标记；
簇使用 Tag 模式并以 `{}` 包围。

### 浮点格式（探针 `probe_float_format.vi`）

| 值 | 输出 |
| --- | --- |
| 1.5 | `1.5` |
| 0.1 | `100m` |
| 0.3333333333333333 | `333.333333m` |
| 100 | `100` |
| 0.000001 | `1u` |
| 0.0000001 | `100n` |
| 1e20 | `100E` |
| 1234567.89 | `1.234568M` |
| -2.5 | `-2.5` |
| 1.0000005 | `1.000001` |
| single 1.5 | `1.5` |

结论：采用工程计数法，尾数落在 `[1, 1000)`，指数取 3 的倍数并配 SI 后缀；
尾数保留 6 位小数后去掉末尾的 0。

### 解码

| 输入 | 类型 | 结果 |
| --- | --- | --- |
| `Off` | bool | FALSE |
| `0x1234` | int32 | 4660 |
| `1.23k` | double | 1230.0 |
| `a%2Cb%3Bc` | string | `a,b;c` |
| `[1,2,3]` | array{int32} | [1,2,3] |
| `beta` | uint8{alpha,beta,gamma} | 索引 1 |

解码结果的完整 blob 记录在 `tests/labview_api_string_samples.py` 的 `DECODE_BLOBS`。

### 整数越界（探针 `probe_integer_range.vi`）

`Convert API String Arguments to Data(variant).vi` 的输出变体固定为 U64，数据区 8 字节大端；
`Type` 端子不参与范围校验。

| String | Type | 输出数据 | error |
| --- | --- | --- | --- |
| `256` | uint8 | `00 00 00 00 00 00 01 00` | 无 |

## SAFESTR / ERRSTR 全样本实测

探针 `probe_safestr.vi`、`probe_safestr_detail.vi`、`probe_safestr_bytes.vi`、
`probe_safestr_roundtrip.vi`（SAFESTR）与 `probe_errstr.vi`、`probe_errstr_detail.vi`、
`probe_errstr_marker.vi`、`probe_errstr_ws.vi`、`probe_errstr_ws2.vi`、
`probe_errstr_bytes.vi`、`probe_errstr_roundtrip.vi`（ERRSTR）由 `gen_call_probe.py`
与 `gen_roundtrip_specs.py` 生成。实测值固化为 `tests/labview_safestr_samples.py` 与
`tests/labview_errstr_samples.py`。

换行、制表符样本用 `Flatten To String` 读回字节，避免 XML 传输把 CR 归一为 LF。

### SAFESTR 编码（String / Path / Tag / Refnum 文本）

覆盖关键字各形态、`%`、回车 / 换行 / 制表符、路径、Tag、VISA 与 IVI 资源名、非 ASCII、
已是安全串的输入，以及 `Ignore Argument Type` 两个取值；结果与实现一致，未发现差异。
非 ASCII 不被转义（`中文,测试` → `<SafeStr>中文%2C测试`）。

### SAFESTR 还原：回填的是关键字表，不是百分号

| 输入 | 输出 | 结论 |
| --- | --- | --- |
| `<SAFESTR>%41` / `%7E` / `%20` / `%80` / `%C3%A9` / `%E4%B8%AD` / `%00` / `%5C` | 原样 | 非关键字序列不还原 |
| `<SAFESTR>%2c` | `%2c` | 十六进制必须大写 |
| `<SAFESTR>%252C` | `%2C` | 先换关键字、再换 `%25`，结果不再二次还原 |
| `<SAFESTR>%25%41` | `%%41` | 同上 |
| `<SAFESTR>100%25` | `100%` | `%25` → `%` |
| `<SAFESTR>%0D%0A`（字节读回） | `\r\n` | 回车换行是关键字，正常还原 |
| `<SAFESTR>a%09b` / `%2F%2F` / `%3E%3E%3E%3E` | `a\tb` / `//` / `>>>>` | 关键字表的 `%Hex` 形式 |
| `<SAFESTR>%2D%3E%7C%2D%3E…` | `->\|->…` | 长关键字先替换 |
| `<SAFESTR><SAFESTR>abc` | `<SAFESTR>abc` | 只去开头的一个标记 |
| `<SafeStr>abc<SafeStr>` | `abc<SafeStr>` | 结尾的标记保留 |
| ` <SAFESTR>%2C` | 原样 | 标记必须紧邻开头 |
| `<>abc` | 原样 | 空标记不算标记 |
| `<HEXSTR>2600` | 原样 | 非 SAFESTR 标记不处理 |
| `<SAFESTR>a%zzb` / `<SAFESTR>a%2` | `a%zzb` / `a%2` | 坏转义原样保留 |
| `<SAFESTR>\20\20tail\20\20` | `  tail  ` | 还原本身不裁两端空白 |
| `%41`（Force Convert） | `%41` | 强制转换同样不还原非关键字序列 |

### SAFESTR 往返（Python 写 → LabVIEW 还原）

`probe_safestr_roundtrip.vi` 把 Python 编码器的输出交给
`CSM - Revert Arguments-Safe String.vi`（`Force Convert` 取 True），26 个样本全部还原回原文本。

例外：输入文本本身以 `<SafeStr>` 开头时（`<SafeStr>a%2Cb` → `<SafeStr>a%252Cb`），
还原结果 `a%2Cb` 又会被当成带标记的串处理，比原文本少一层标记。

### ERRSTR 编码

| Error `(status, code, source)` | Argument |
| --- | --- |
| `(True, -1, "plain")` | `<ErrStr>[Error: -1]plain` |
| `(True, 42, "a,b;c")` / `(True, 42, "100%")` | `<ErrStr>[Error: 42]a%2Cb%3Bc` / `100%25` |
| `(True, 7, "line1\r\nline2")` / `(True, 1, "a\tb")` | `…line1%0D%0Aline2` / `…a%09b` |
| `(False, 1, "warning text")` / `(False, -2, "neg warning")` | `<ErrStr>[Warning: 1]…` / `<ErrStr>[Warning: -2]…` |
| `(True, ±I32 边界, …)` | 十进制原样写出 |
| `code = 0`（任意 status / source） | 空串 |
| `(True, 1, "")` / `(True, 3, "")` | `<ErrStr>[Error: 1]` / `<ErrStr>[Error: 3]` |
| `(True, 1, "<>")` / `"a;b"` / `">>>>"` / `[Error: 5]text` | 描述只转义关键字，`<>` 与 `[` `]` 原样 |
| `(True, 1, "  pad  ")` | `<ErrStr>[Error: 1]  pad  `：编码不裁描述 |
| `(True, 1, "C:\path\x")` | 反斜杠不是关键字，原样写出 |

`error` 簇常量里的字符串不加引号（`[true,1,plain]`）；加引号时引号会成为描述的一部分
（`[true,1,"quoted text"]` → 描述为 `"quoted text"`）。

### ERRSTR 解码

| Argument | 结果 `(status, code, source)` | 结论 |
| --- | --- | --- |
| `""` / `"   "` | `(False, 0, "")` | 空白即无错误 |
| `<ErrStr>[Error: -1]plain` | `(True, -1, "plain")` | 头部解析 |
| `<ErrStr>[Warning: 42]warn` | `(False, 42, "warn")` | `Warning` → status False |
| `<ErrStr>[WARNING: 1]w` / `<ErrStr>[warning: 3]w` | status False | `Kind` 不区分大小写 |
| `<ErrStr>[error: 5]lower` / `<ErrStr>[Notice: 3]n` / `<ErrStr>[ERROR: 3]e` | `(True, 5/3, …)` | `Kind` 可是任意字母词，非 `Warning` 即错误 |
| `<ErrStr>[Error:5]…` | code 5 | 冒号后无空格也可 |
| `<ErrStr>[Error:   5]y` | `(True, 5, "y")` | 冒号后可多空格 |
| `<ErrStr>[Error: +3]p` | `(True, 3, "p")` | 允许 `+` 号 |
| `<ErrStr>[Error: 5 ]y` / `[Error 5]y` / `[Err:or: 5]y` / `[[: 5]y]` / `[ Error : 3 ]s` / `[[Error: 5]]y` | `(True, 0, 原文)` | 头部写法不合法即整段作为 source |
| `<ErrStr>[Error: abc]x` | `(True, 0, "[Error: abc]x")` | 数字不合法 |
| `[Error: 5]no marker` / `  [Error: 5]y` | `(True, 5, "no marker"/"y")` | 无标记也解析，解析前跳空白 |
| `<ErrStr>\r\n[Error: 5]y` | `(True, 5, "y")` | 标记后可跟空白 |
| `<ErrStr>xx[Error: 5]y` | `(True, 0, "xx[Error: 5]y")` | 头部必须紧邻（跳空白后）开头 |
| `<ErrStr>[[Error: 5]]y` | `(True, 0, 原文)` | `Kind` 不含 `[` |
| `<HEXSTR>[Error: 1]x` / `<Anything>[Error: 1]x` | `(True, 0, 原文，含标记)` | 未知标记不剥离、不解析 |
| `<SAFESTR>[Error: 1]x` | `(True, 0, "[Error: 1]x")` | `SAFESTR` 标记剥离后不再解析头部 |
| `<SAFESTR>a%2Cb` | `(True, 0, "a,b")` | 该分支的文本按 SAFESTR 还原 |
| `<HEXSTR>2600` / `<ErrStr>` | `(True, 0, "<HEXSTR>2600" / "")` | 无法解析时整段作为 source |
| `<ErrStr>[Error: 1]a%2D%3Eb` / `a%09b` / `100%25` | `(True, 1, "a->b" / "a\tb" / "100%")` | source 按 SAFESTR 规则还原 |
| `<ErrStr>[Error: 1]a%41b` / `a%2cb` / `a%C3%A9b` | 原样 | 非关键字序列不还原 |
| `<ErrStr>[Error: 1]a%252Cb` | `(True, 1, "a%2Cb")` | 同上 |
| `<ErrStr>[Error: 2147483648]overflow` | `(True, 2147483647, "overflow")` | code 越界按 I32 饱和 |
| `<ErrStr>[Error: -2147483649]y` | `(True, -2147483648, "y")` | 同上 |
| `<ErrStr>[Error: 0]x` | `(True, 0, "x")` | `code` 为 0 时 status 仍按 Kind |
| `<ErrStr>  tail  ` / `<ErrStr>[Error: 5]  spaced  ` | `"tail"` / `"spaced"` | source 去两端空白 |
| `<ErrStr>\20\20tail\20\20` | `"tail"` | 同上 |
| `<SAFESTR>\20\20tail\20\20` | `"  tail"` | `SAFESTR` 分支只去尾部空白 |

### ERRSTR 往返（Python 写 → LabVIEW 解析）

Python 编码器写出的 22 个错误参数交给 `CSM - Convert Argument to Error.vi`，
除 `code = 0`（编码为空串）外全部解析回原错误簇；`code = 0` 的样例解析结果为
`(False, 0, "")`。

### LabVIEW 字符串的字节编码

`Convert Argument to Error` 返回的描述按 LabVIEW 本地代码页存放（本机中文为 GBK：
`中文` → `D6 D0 CE C4`）。非 ASCII 样本只在编码方向（经 XML 读回）纳入基线，
字节级往返不写进基线。

## HEXSTR 全类型双向实测

探针 `probe_hexstr_encode.vi`（LabVIEW 产）、`probe_hexstr_decode.vi`（Python 产）由
`gen_roundtrip_specs.py` 与 `gen_call_probe.py` 生成，类型表见
`tests/labview_type_cases.py`（两个方向用同一批样本，键一一对应），
实测值固化为 `tests/labview_hexstr_samples.py`。

覆盖的类型：I8 / I16 / I32 / I64、U8 / U16 / U32 / U64、SGL / DBL、CSG / CDB、
Boolean、String（含空串与含关键字）、Path、Picture、Refnum、枚举（U8 / U16 / U32 / U64）、
Timestamp、数组（I32、U8、Boolean、String、空、2D、3D、簇、簇 2D 数组）、
簇（含嵌套簇、含 2D 数组字段）、错误簇、空变体、变体、波形。

| 方向 | 覆盖 | 结果 |
| --- | --- | --- |
| LabVIEW 产 → Python 解 | 34 个可用 AIXML 常量表达的类型经 `Convert Data to HexStr.vi` | 逐字节一致（`uint64` 枚举除外） |
| Python 产 → LabVIEW 解 | 43 个类型的 Python HEXSTR 经 `Convert HexStr to Data.vi` 解出后再展平 | 逐字节一致（`refnum`、`uint64` 枚举除外） |

实测结论：

- 复数 AIXML `Constant` 写不出虚部（`complexsingle` / `complexdouble` 类型可用，`value` 只保留实部），
  因此 HEXSTR 探针只在「Python 产 → LabVIEW 解」方向覆盖；LabVIEW 能正确还原 CSG / CDB 的
  variant 内存映像。API String 的复数编码方向由单精度探针用 `Re/Im To Complex` 节点覆盖。
- 波形与变体（含内层变体）两个方向都字节一致。
- `refnum`（类型码 `0x70`）与 `uint64` 枚举（`0x18`）LabVIEW 2026 不支持：
  `Convert HexStr to Data.vi` 对两者返回 error out（source 为 `SubVI in ...`），
  `Constant` 写 `uint64{alpha,beta}` 得到的也不是该类型（与 Python 的 blob 不同字节）。
  Python 侧仍能编解码这两个类型，但它们无法经 HEXSTR 与 LabVIEW 互操作。
- 枚举 U8 / U16 / U32 两个方向都字节一致，说明这三种枚举在 LabVIEW 的 variant 里可用。

## CSM API String 全类型双向实测

探针 `probe_api_encode.vi`、`probe_api_formats.vi`、`probe_api_roundtrip.vi` 由
`gen_roundtrip_specs.py` 生成规格，类型表在 `tests/labview_type_cases.py`，
文本用例表在 `tests/labview_api_string_cases.py`（覆盖上游 `CSM-API-String-Arguments-Support`
测试用例演示的文本形式），实测值固化为 `tests/labview_api_string_samples.py`。

`Convert API String Arguments to Data(variant).vi` **会重建自己的变体类型**：整数一律
U64、浮点一律 DBL、字符串叫 `Origin Argument String`、数组元素是变体，因此解码方向的
字节无法与 Python 声明的类型逐字节比对，只能比对取值。

### 触达范围

| 方向 | 覆盖 | 结果 |
| --- | --- | --- |
| LabVIEW 产 → Python 解 | 35 个类型的 `Data To API String Arguments.vi` 输出 | 31 个逐字符一致，4 个差异见下 |
| LabVIEW 产 → Python 解 | 140 条上游文本形式的解码取值 | 105 条一致，其余为差异或已知取值形态 |
| Python 产 → LabVIEW 解 | 35 个类型的 Python 文本交给 LabVIEW 解码 | 无报错（`array_u8_3d` 见下），取值一致 |

### 已修正的差异

| 项 | 实测 | 处理 |
| --- | --- | --- |
| 自定义格式串的时间戳 | `2023-10-11 22:54:33(%<%Y-%m-%d %H:%M:%S>T)` 在 UTC+8 上等于 `2023-10-11T14:54:33.000Z`，即按**本机时区**解释 | Python 解码改用本机时区，编码写出本机墙钟时间 |
| 三维及以上数组 | 编码报 `Array Dim > 2`，解码报 `DataType is not supported.` | Python 两个方向都拒绝，`MAX_DIMS = 2` |

### 保留的差异（Python 更严格或按上游文档）

| 用例 | LabVIEW | Python |
| --- | --- | --- |
| 空串配非零原型（`empty_bool/int/dbl/array`） | 返回类型的默认值（`False` / `0` / `[0]`） | 按上游文档返回原型值 |
| 无法解析的标量文本（`D`、`a`） | 返回 `0` 且不报错 | 抛 `ArgumentFormatError` |
| 一维目标配行分隔符、非数字元素（`arr_*_02..08`） | 静默给出错误结果（上游把这类输入标为不正确写法） | 抛 `ArgumentFormatError` |
| 未识别的布尔词（`Open`、`Non-null`、`Nonnull`、`nullx`） | 返回原型值 | 按上游字符串对匹配（`Open` → True、`Non-null` → True） |
| 枚举的 `[序号][分隔符][枚举文本]` 写法 | 只把整段当枚举文本匹配，匹配不到就报 `Unknown Enum Value` | 额外接受这种写法并取序号 |
| 无 Tag 模式的嵌套簇 | 按展开后的叶子顺序赋值（第 5 个值写进子簇的第二个字段） | 按顶层字段顺序赋值 |
| 空数组的编码 | 输出空串 | 输出 `[]`（LabVIEW 能正确解码 `[]`） |
| 时间戳的编码 | 对任何输入都输出当前时间（疑似 VI 缺陷） | 输出实际时刻 |

枚举的其他实测结论：`Kind` 之外还支持裸序号（`"3"` → 下标 3）；枚举项自带序号时按
**枚举文本匹配优先**（枚举项 `1- AAA,5 - BBBB,9 - CCCC`：`"AAA"` → 0、`"5"` → 1、`"9 - CCCC"` → 2）；
匹配不区分大小写、支持正则、从第一项起找首个命中。
| `-1` | uint8 | `FF FF FF FF FF FF FF FF` | 无 |
| `128` | int8 | `00 00 00 00 00 00 00 80` | 无 |
| `-129` | int8 | `FF FF FF FF FF FF FF 7F` | 无 |
| `65536` | uint16 | `00 00 00 00 00 00 01 00` | 无 |
| `255` | uint8 | `00 00 00 00 00 00 00 FF` | 无 |
| `abc` | uint8 | `00 00 00 00 00 00 00 00` | 无 |

结论：该 VI **不校验取值范围**，文本被解析成数值后原样放进 U64；非法文本解析为 0 且不报错。

### 单精度（探针 `probe_float_precision.vi`）

`Data To API String Arguments.vi`，同一数值分别以 double 与 single 常量送入：

| 输入 | 类型 | 输出 |
| --- | --- | --- |
| `0.1` | double | `100m` |
| `0.1` | single | `100.000001m` |
| `0.3333333333333333` | double | `333.333333m` |
| `0.3333333333333333` | single | `333.333343m` |
| `1.2345678901234567` | double | `1.234568` |
| `1.2345678901234567` | single | `1.234568` |

结论：该 VI **按声明类型收窄**，single 的输出是单精度取值经工程计数法格式化后的结果，
与 double 不同。因此 SGL 的编码与解码都在 Python 侧收窄到单精度。

#### CSG / CDB（探针 `probe_float_precision.vi`）

AIXML 的 `Constant` 接受 `complexsingle` / `complexdouble` 类型名，但 `value` 文本无法写出
虚部（`0.1 + 0.2i`、`0.1,0.2` 等写法都只保留实部），因此探针改用 `Re/Im To Complex` 节点
由两个 `single` / `double` 常量构造复数。

`Data To API String Arguments.vi`（`Re/Im To Complex` 后的复数送入）：

| 实部 + 虚部 | 类型 | 输出 |
| --- | --- | --- |
| `single 0.1` + `single 0.3333333333333333` | CSG | `100.000001m +333.333343mi` |
| `single 1.5` + `single -2.5` | CSG | `1.5 -2.5i` |
| `single 1.2345678901234567` + `single 0.1` | CSG | `1.234568 +100.000001mi` |
| `double 0.1` + `double 0.3333333333333333` | CDB | `100m +333.333333mi` |
| `double 1.5` + `double -2.5` | CDB | `1.5 -2.5i` |

结论：

- CSG 与 SGL 一致：实部与虚部**各自**按 IEEE754 收窄到单精度（`0.1` → `100.000001m`、
  `1/3` → `333.333343m`），CDB 按双精度输出；两端都不存在「只收窄一次」的中间形态。
- 输出文本为 `a +bi` / `a -bi`，虚部符号前固定有一个空格。

`Convert API String Arguments to Data(variant).vi`（`Type` 由 `Re/Im To Complex` 构造）：

| String | Type | 输出 Data（变体类型） |
| --- | --- | --- |
| `1.5 +2.5i` | CSG / CDB | CDB（`0x0D`），`1.5`、`2.5` |
| `1.5 -2.5i` | CSG / CDB | CDB（`0x0D`），`1.5`、`-2.5` |
| `0.1 +0.3333333333333333i` | CSG | CDB（`0x0D`），双精度原值 `0.1`、`0.3333333333333333` |
| `0.1 +0.3333333333333333i` | CDB | CDB（`0x0D`），同左 |
| `1.2345678901234567 -2.3456789012345678i` | CSG | CDB（`0x0D`），双精度原值（未收窄） |
| `0.1` | single / double | DBL（`0x0A`，类型名 `Float`），`0.1` |

结论：

- 解码端按自身规则重建变体类型（整数 U64、浮点 DBL、复数 CDB），`Type` 只用于识别类型，
  不保留单精度；CSG 解码不做额外收窄，与 SGL 解码输出 DBL 的行为一致。Python 侧的 CSG
  解码收窄沿用 SGL 的规则，用于保证往返。
- 解码器只在**虚部符号前有空格**时正确解析实部小数部分：`1.5+2.5i` 解析为实部 `1.0`、
  `1.5-2.5i` 解析为 `1.0` 与 `+2.5`、`2+2.5i` 解析为实部 `0`；带空格时取值正确。
  Python 编码输出带空格的写法，解码同时接受有无空格的写法。

### Enum 匹配顺序（探针 `probe_enum_match.vi`）

枚举类型为 `uint8{A[B],Autumn,Run(1),C++,Plan Z}`，标签本身含正则元字符：

| String | 数据区下标 | error |
| --- | --- | --- |
| `Autumn` | 1 | 无 |
| `aut` | 1 | 无 |
| `A[B]` | 0 | 无 |
| `Run(1)` | 2 | 无 |
| `C++` | 3 | 无 |
| `[CP]lan Z` | 4 | 无 |
| `2` | 2 | 无 |
| `zzz` | 0 | status=1，code=1，`(Unknown Enum Value <zzz>) ... 5970001` |

结论：该 VI **先做完整匹配，再做正则匹配**——`A[B]`、`Run(1)`、`C++` 与标签字面相同，
分别命中 0、2、3；它们作为正则分别失配、匹配 `Run1`、根本不合法。`[CP]lan Z` 没有同名字面
标签，按正则命中 `Plan Z`；`aut` 按正则或子串命中 `Autumn`。

未匹配时该 VI 置 error status=1、code=1，数据区取 0。Python 侧改为抛
`ArgumentFormatError`，与解析侧其他拒绝路径一致。

完整 blob 记录在 `tests/labview_api_string_samples.py` 的 `ENUM_MATCH_BLOBS`。

## LabVIEW ↔ Python 在线互检（规格驱动）

`labview/interop/spec/interop_labview_to_python.vi` 与
`labview/interop/spec/interop_python_to_labview.vi`
把规格里的每个数据用例单独接成一条链路：LabVIEW 侧做本编码方案的编解码，
再用 `System Exec.vi` 调同目录的 `py_harness.py` 完成判定，判定文案落在
`<编码方案> <用例键>` 指示器上。

| 方向 | VI | 用例 | 判定 |
| --- | --- | --- | --- |
| A：LabVIEW 编码 → Python 解码 | `interop_labview_to_python.vi` | 118 | 113 PASS、5 DIVERGE |
| B：Python 编码 → LabVIEW 解码 | `interop_python_to_labview.vi` | 125 | 121 PASS、4 DIVERGE |

DIVERGE 与 `py_harness.py` 里登记的差异一致：方向 A 为 `hex_enum_u64`、
`api_enum_u64`、`api_timestamp`、`api_array_u8_3d`、`api_array_empty`；
方向 B 为 `py_hex_refnum`、`py_hex_enum_u64`、`py_api_enum_u64`、`py_api_timestamp`。

链路搭通过程中在 LabVIEW 侧测到的事实：

- `System Exec.vi` 不关闭子进程的标准输入。子进程读到 EOF 会一直阻塞，VI 停在
  `System Exec` 上不再出结果；`py_harness.py` 因此只在 0.5 秒内收一次输入。
- `Flatten To String` 只压数据区，不带 variant 头。要交给 Python 当 variant 解析，
  需先用 `To Variant` 包一层（方向 B 的字符串与错误簇输出即如此）。
- variant 里的字符串按 UTF-8 解字节，而 LabVIEW 写字符串用本机代码页，非 ASCII
  内容会解成代理转义码点，需按本机代码页拨回文本再比对。
- `Python Node` 无法用 AIXML 生成：生成器把它的动态端子建成 void，`ValidateAIXML`
  报 `The type of the source is void. The type of the sink is string.`；NI 的
  unsupported 列表也包含 Python / C# 互操作封装，因此这里用 `System Exec.vi` 搭桥。
- 解释器不能用 Microsoft Store 的 `python.exe` 别名：从 `System Exec.vi` 启动的
  子进程会挂住；互检 VI 的命令常量指向 `.venv\Scripts\python.exe`。

## 按数据类型拆分的互检矩阵

`labview/interop/<编码方案>/<数据类型>.vi` 把一个数据类型接成一个用例 VI，同一个 VI 里接两个方向。
生成器 `labview/interop/gen_matrix_vies.py`，Runner `labview/interop/run_matrix_vies.py`，
VI 内嵌 Python 代码的入口是 `labview/interop/check.py`（用例表与判定复用 `spec/py_harness.py`）。

| 编码方案 | 子文件夹 | 用例数 | 一个用例对应 |
| --- | --- | --- | --- |
| SAFESTR | `safestr/` | 26 | 一种字符串形态 |
| ERRSTR | `errstr/` | 22 | 一种错误簇形态 |
| HEXSTR | `hexstr/` | 43 | 一个数据类型（含 LabVIEW 常量表达不出的） |
| API String | `api_string/` | 35 | 一个数据类型（有 LV 常量与 Python 侧原型） |

两个方向的链路：

- 方向 A（指示器 `lv2py`）：LabVIEW 常量 → 本方案的编码 VI → 参数字符串接 `py.Check CSM Argument.vi` 的
  `CSM Argument`；Python 用仓库代码解码并与声明数据比对，该子 VI 的 `matched` 输出就是判定。
  Python 侧同时把判定文案写进 `<临时目录>/csm_interop.<编码方案>.<用例>.verdict.txt`，VI 不读它，
  Runner 只在汇总里带出来供排查。
- 方向 B（指示器 `py2lv`）：`py.Generate CSM Argument.vi` 的 `String` 输出就是 Python 编出的参数字符串，
  VI 拿它经解码 VI 解出数据，再与声明数据比对。
  比对方式由 `gen_matrix_vies.py` 的 `compare` 声明：`const` 用 `Equal?` 直接比解码结果与方向 A 规格的第一个常量，
  `reencode` 把解码结果编回文本再与 Python 写出的文本逐字符比。

运行：`python labview/interop/run_matrix_vies.py [--only <编码方案> ...] [--suffix <数据类型> ...]`。

跑全量要分批：同一个 LabVIEW 实例里累积到约 100 个用例后 lvai 服务会卡成 `Error 1018`（见「链路事实」），
分批（每批 40~80 个）跑，卡住就重启 LabVIEW 再继续；`--out` 每批写一个文件，汇总时把它们合起来看。
每个用例的 `reused` 标记表示生成时报了 `Error 1357`（同名 VI 已在内存），磁盘上还是上一版框图，需要重启 LabVIEW 后重跑。

### 链路事实

- 两个桥子 VI 用 `Call` 直接调用，`target` 写 VI 名字。`Call` 只认**属于当前打开工程**的 VI
  （`lvai_describe_vi` 的 `owningProjectName` 非空），或 **`user.lib` 里安装的库 VI**。
  只把仓库里的 VI 放到磁盘上时（打开它、把它运行一次、把库挂进一份工程副本都不算），
  `ValidateAIXML` 可能过，`ConvertAIXMLToVI`（存盘）报 `Error 53`；而且这个工程归属是运行时状态，
  换一份打开的工程副本后原本能解析的 VI 立刻失效。
  装到 `user.lib` 之后就不一样：裸名 `py.Check CSM Argument.vi` 立刻可以 `Call`，装的时候不必重启 LabVIEW；
  两个桥子 VI 直接放在 `user.lib/CSM Python Bridge/` 下，不包 lvlib（我们自己的库装到 user.lib 后用「库限定名」
  反而报 53，只有 CSM 那种已注册的库可以，两者登记方式不同）。旧版包过的 `CSM Python Bridge.lvlib`
  由 `install()` 顺手删掉。
  两个桥子 VI 因此由 `labview/interop/bridge_install.py` 装到 `<user.lib>/CSM Python Bridge/`，
  副本是仓库 `labview/templates/` 两个文件的逐字节拷贝，Runner 启动时自动确保副本与仓库一致。
- `py.Check CSM Argument.vi` 里 `Open Python Session` 的 `Python version` 枚举默认值是 `3.9`，
  对应的解释器装在 `%LOCALAPPDATA%\Programs\Python\Python39`（python.org 3.9.13）。
- 跨语言的数据通道就是子 VI 的端子：`CSM Argument` / `python code` / `function name` 进，`matched` / `String` 出；
  临时目录文件只是 Python 侧留下的判定文案，不参与 VI 接线。
- 临时文件名由 Python 的 `tempfile.gettempdir()` 拼出，Python 侧先写临时文件再 `os.replace`，读侧不会看到写一半的内容。
  `check.py` 在 LabVIEW 的 Python 里按**本机代码页**写这个文件，Runner 读它时先试 UTF-8、失败再按本机代码页解。
- Runner 每个用例运行前把判定文件写成 `PENDING`，汇总里带出来的原因就不会是被上一轮的结论冒充。
- 读出指示器的是 helper 自己的 `error out`：`RunVIAndReadValues` 返回的 `errorCode` 不是被测 VI 的。

### 用例 VI 的命名

四个方案之间有 34 个同名数据类型（`i32.vi`、`string.vi`、`cluster.vi` 等），直接放在一起会撞名。
用例 VI 因此把方案名写进名字：`labview/interop/<方案>/<方案>_<数据类型>.vi`（如 `hexstr/hexstr_i32.vi`）。
名字里用**下划线**而不是点：`hexstr.i32.vi` 这种写法 LabVIEW 会按「库 + VI」解析，反而更易撞名。

试过用 lvlib 承载限定名（四个 `<方案>.lvlib`，成员是该文件夹的用例 VI），放弃的原因是每增删一个用例
都要更新库成员，而工程里的库条目还会被 LabVIEW 自己的保存动作覆盖掉，维护成本高于收益。
现在就一条约束：**用例 VI 名字全局唯一**，由 `tests/test_interop_matrix.py` 的
`test_case_vi_names_are_unique_and_prefixed` 与 `test_no_case_libraries_left` 守住。

工程文件还有两条与 LabVIEW 打交道的经验（与 lvlib 无关，留给以后用）：

- `labview/labview.lvproj` 的条目 URL 相对**工程节点**（比工程文件所在目录多一层）：与工程同目录的文件写
  `URL="../x.vi"`。写成 `URL="x.vi"` 会被解析到 `<...>.lvproj/x.vi`：工程照常打开（`errorCode 0`），
  但条目落进 `missingFiles`（`Invalid file/path`）。
- LabVIEW 会把自动加进工程的条目写回 `.lvproj`（多出探针 VI 条目、覆盖掉手工加的条目）。
  只要打开过工程并在里面新建 / 打开过 VI，`git status` 就可能出现工程文件被改，改动工程后要重新核对这个文件。

### 结果（LabVIEW 2026，126 个用例，无 FAIL）

| 编码方案 | 方向 A（`lv2py`） | 方向 B（`py2lv`） |
| --- | --- | --- |
| SAFESTR | 26 PASS | 25 PASS、1 DIVERGE |
| ERRSTR | 22 PASS | 22 PASS |
| HEXSTR | 34 PASS、1 DIVERGE | 40 PASS、3 DIVERGE |
| API String | 31 PASS、4 DIVERGE | 24 PASS、10 DIVERGE |

- 方向 A 少 8 个用例：HEXSTR 的 `cdb` / `csg` / `null` / `picture` / `refnum` / `timestamp_frac` /
  `variant` / `waveform`——LabVIEW 的常量语法表达不出这些类型。
- 方向 B 少 1 个用例：API String 的 `array_u8_3d`——API String 解不出三维数组。
- 发散共 19 处，全部是已登记的 LabVIEW 侧或格式差异，没有本仓库缺陷：
  - 方向 A 5 处：`hexstr/enum_u64`（uint64 枚举不可表达）、`api_string/enum_u64`（同上）、
    `api_string/timestamp`（LabVIEW 对任何时间戳都输出当前时间）、`api_string/array_empty`
    （LabVIEW 输出空串，Python 输出 `[]`）、`api_string/array_u8_3d`（LabVIEW 报 `Array Dim > 2`）。
  - 方向 B 共 14 处：与方向 A 共有的 4 处（`hexstr/enum_u64`、`api_string/enum_u64`、
    `api_string/timestamp`、`api_string/array_empty`），另有
    `safestr/marker_input`（文本自身以 `<SafeStr>` 开头，往返丢一个标记）、
    `hexstr/refnum`（variant 不支持引用号）、`hexstr/null`（空变体编不回十六进制），
    以及 API String 含簇的 7 个用例（`cluster` / `error` / `error_ok` / `array_cluster` /
    `array_cluster_2d` / `cluster_nested` / `cluster_array2d`，都是解码丢簇字段名）。

### 本轮测到的 LabVIEW 侧行为

- **API String 解码丢簇字段名**：`Convert API String Arguments to Data(variant).vi` 解出的簇，字段名是类型名
  （`Numeric` / `Boolean` / `Origin Argument String`），不是 `Type` 原型里的字段名。取值一致，所以方向 A 通过；
  方向 B 的「解码再编回」文本与 Python 写出的文本不同（`{a:1;b:x}` → `{Numeric:1;Origin Argument String:x}`）。
  这条只在比对编码文本时可见：规格驱动的互检比的是展平后的字节与取值，看不到字段名。
- **空变体编不回十六进制**：`CSM - Convert HexStr to Data.vi` 解出的空变体交给 `CSM - Convert Data to HexStr.vi` 得到空串。
- **AIXML 的 `Equal?` 不能比较簇**：比较簇报
  `The type of the source is cluster of 3 elements. The type of the sink is boolean.`；
  比较字符串与变体正常。ERRSTR 的方向 B 因此走 `reencode`。
- **内部告警弹窗会卡住 lvai 服务**：一次运行中出现 `TD80ReadWrite.cpp` line 1402 的 LabVIEW 内部告警窗口，
  弹窗期间所有 RPC 失败（表现为整组用例 `stage: run`、没有指示器值）；关掉窗口即恢复。
  Runner 对「找不到 lvai 端口」等 15 秒后重试一次。
- 同一个 VI 在内存里时 `ConvertAIXMLToVI` 报 `Error 1357`；Runner 遇到 1357 就沿用磁盘上的版本继续跑。

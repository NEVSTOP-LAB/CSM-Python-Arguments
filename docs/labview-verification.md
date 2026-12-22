# LabVIEW 侧验证

本页的对照结果记录于 Python 编解码迁移到 CSM-C-Arguments 之前，描述当时的 LabVIEW 实测基线。
当前 Python 包将编解码委托给随包的 CSM-C-Arguments 原生库，行为以该 C 实现为准；历史结果不
代表当前版本的逐项互操作结论。验证方式仍为：用 AIXML 生成探针 VI，在 LabVIEW 2026 (64-bit)
上运行，把结果读回后与 Python 的输出逐字节比对。

## 探针生成

`labview/` 下提供两个生成脚本，输入是 JSON 规格，输出是 AIXML 文档：

| 脚本 | 作用 |
| --- | --- |
| `gen_probe.py` | 生成“常量 → To Variant → Flatten To String / Variant To Flattened String”的探针，输出 blob、数据区与 TD 的十六进制字符串 |
| `gen_call_probe.py` | 生成调用 CSM 库自身 VI 的探针，把调用结果（含数组）转成文本读出 |
| `gen_roundtrip_specs.py` | 用 Python 编码器的输出生成「Python 产 → LabVIEW 解」的规格，输入清单读编码侧规格 |

规格文件位于 `labview/specs/`，生成的 `.xml` 写入 `labview/interop/probes/`（不纳入版本管理）。

探针 VI 本身提交到 `labview/`，作为可复现的验证记录。

## 验证结果

### 1. variant 二进制格式（24 个数据类型样本）

探针 `probe_core.vi`、`probe_wf2.vi`、`probe_types.vi` 覆盖：

| 分组 | 样本 |
| --- | --- |
| 定长数值 | I8 / I16 / I32 / I64 / U8 / U16 / U32 / U64 / SGL / DBL |
| 其他标量 | Boolean、String、Path、枚举 `uint8{alpha,beta,gamma}` |
| 容器 | 1D Array（I32 / U8 / Boolean / String）、2D Array(I32)、Cluster ×3、错误簇 |
| 扩展类型 | Timestamp、Waveform |

比对内容与结果：

| 比对项 | 结果 |
| --- | --- |
| `build_blob` 与 LabVIEW `Flatten To String` 的完整 blob | 24/24 字节一致 |
| `build_td` 与 `Variant To Flattened String` 的 type string | 24/24 字节一致 |
| 数据区切分与 LabVIEW 的 data string | 24/24 字节一致 |
| 解析 LabVIEW 的 blob 还原出原值 | 24/24 一致 |

### 2. variant 数据被 LabVIEW 接受

`CSM - Convert HexStr to Data.vi` 读取 Python 生成的 HEXSTR 参数，再 `Flatten To String`，
得到与输入完全相同的字节。这说明 LabVIEW 接受并正确重建了 Python 产生的 variant。

### 3. CSM 编解码 VI 的行为一致性

探针 `probe_csm_codec.vi`、`probe_csm_codec2.vi` 直接调用 CSM 库的 VI：

| 被调用的 VI | 覆盖内容 | 结果 |
| --- | --- | --- |
| `CSM - Keywords.vi` | 关键字表与 `%Hex` 形式 | 与 `SafeStr.KEYWORDS` / `KEYWORDS_PERCENT` 完全一致 |
| `CSM - Argument Type.vi` | 类型标记提取（含大小写与空标记） | 8/8 一致 |
| `CSM - Make String Arguments Safe.vi` | 安全编码（含 `Ignore Argument Type`） | 9/9 一致 |
| `CSM - Revert Arguments-Safe String.vi` | 安全还原（含 `Force Convert`） | 3/3 一致 |
| `CSM - Convert Error to Argument.vi` | 错误簇编码（含 code 为 0、关键字、`%`） | 7/7 一致 |
| `CSM - Convert Data to HexStr.vi` | HEXSTR 编码 | 3/3 一致 |
| `CSM - Convert HexStr to Data.vi` | HEXSTR 解码 | 往返字节一致 |

### 4. CSM API String 文本

探针 `probe_api_string.vi`、`probe_float_format.vi` 调用
`Data To API String Arguments.vi` 与 `Convert API String Arguments to Data(variant).vi`。

| 比对项 | 结果 |
| --- | --- |
| 编码（Boolean、整数、浮点、String、Path、1D/2D 数组、簇、错误簇、枚举） | 12/12 与 LabVIEW 输出逐字符一致 |
| 浮点工程计数法 | 10/10 一致 |
| 解码（布尔对、`0x` 整数、数量级浮点、安全字符串、数组、枚举） | 6/6 与 LabVIEW 结果一致 |
| LabVIEW 解码产出的 variant blob 交 Python 还原 | 4/4 一致 |
| 整数越界的解码语义（`256` 配 U8、`-1` 配 U8、`128` 配 I8、`abc` 配 U8 等 7 例） | 与实测一致 |

### 5. SAFESTR / ERRSTR 全样本双向覆盖

探针 `probe_safestr.vi`、`probe_safestr_detail.vi`、`probe_safestr_bytes.vi`、
`probe_safestr_roundtrip.vi` 覆盖 SAFESTR。`probe_errstr.vi`、`probe_errstr_detail.vi`、
`probe_errstr_marker.vi`、`probe_errstr_ws.vi`、`probe_errstr_ws2.vi`、`probe_errstr_bytes.vi`、
`probe_errstr_roundtrip.vi` 覆盖 ERRSTR。两种编码方案各有自己的规格与探针，
`*_roundtrip.json` 由 `gen_roundtrip_specs.py` 生成。

| 方向 | 覆盖 | 结果 |
| --- | --- | --- |
| LabVIEW 产 → Python 解 | Make String Arguments Safe（29 例：关键字各形态、`%`、CR/LF/Tab、路径、Tag、VISA/IVI、非 ASCII、`Ignore Argument Type`） | 全部一致 |
| LabVIEW 产 → Python 解 | Revert Arguments-Safe String（42 例：标记大小写与位置、关键字表、非关键字 `%XX`、`%25` 顺序、坏转义） | 全部一致，修正了 Python 侧的百分号解码 |
| LabVIEW 产 → Python 解 | Convert Error to Argument（22 例：code 边界、code=0、关键字与 `%`、非 ASCII、空描述） | 全部一致 |
| LabVIEW 产 → Python 解 | Convert Argument to Error（57 例：头部写法、标记种类、空白、越界 code、source 还原） | 全部一致，修正了解码语义 |
| Python 产 → LabVIEW 解 | Python 写出的 26 个安全串经 Revert（Force Convert）还原 | 全部还原回原文本 |
| Python 产 → LabVIEW 解 | Python 写出的 22 个错误参数经 Convert Argument to Error 解析 | 非零 code 全部解析回原错误簇 |

换行、制表符样本用 `Flatten To String` 读回字节，避免 XML 传输把 CR 归一为 LF。

### 6. HEXSTR 全类型双向覆盖

类型表 `tests/labview_type_cases.py` 列出 44 个样本，两个方向的规格由
`gen_roundtrip_specs.py` 从同一张表生成。

| 方向 | 覆盖 | 结果 |
| --- | --- | --- |
| LabVIEW 产 → Python 解 | 34 个可用 AIXML 常量表达的类型经 `Convert Data to HexStr.vi` | 逐字节一致（`uint64` 枚举除外） |
| Python 产 → LabVIEW 解 | 43 个类型的 Python HEXSTR 经 `Convert HexStr to Data.vi` 解出后展平 | 逐字节一致（`refnum`、`uint64` 枚举除外） |

复数的 AIXML `Constant` 写不出虚部（`complexsingle` / `complexdouble` 类型可用，`value` 只保留
实部），HEXSTR 只在解码方向覆盖；API String 的复数编码方向由 `probe_float_precision.vi` 用
`Re/Im To Complex` 节点覆盖。`refnum` 与 `uint64` 枚举 LabVIEW 2026 不支持，
`Convert HexStr to Data.vi` 对两者报错（已写入基线）。

### 7. CSM API String 全类型双向覆盖

| 方向 | 覆盖 | 结果 |
| --- | --- | --- |
| LabVIEW 产 → Python 解 | 35 个类型的 `Data To API String Arguments.vi` 输出 | 31 个逐字符一致，4 个为已记录差异 |
| LabVIEW 产 → Python 解 | 140 条上游演示文本形式的解码取值 | 105 条一致，其余为已记录差异 |
| Python 产 → LabVIEW 解 | 35 个类型的 Python 文本交给 LabVIEW 解码 | 无报错，取值一致 |

`Convert API String Arguments to Data(variant).vi` 会重建自己的变体类型（整数一律 U64、
数组元素是变体），因此解码方向只能比对取值。差异清单与原因写在
`tests/test_api_string.py` 的 `*_DIVERGENCES`，实测记录在 `labview/README.md`。
CSG / CDB 的单精度与文本格式由 `probe_float_precision.vi` 单独实测，同样记录在 `labview/README.md`。

### 8. 按数据类型拆分的互检矩阵

`labview/interop/<编码方案>/<数据类型>.vi` 把每个数据类型接成一个用例 VI，同一个 VI 里同时跑两个方向，
两个方向都用 `Call` 直接调两个桥子 VI（`labview/templates/py.Check CSM Argument.vi` / `py.Generate CSM Argument.vi`）：
VI 里的常量经本方案的编码 VI 得到参数字符串，接 `py.Check CSM Argument.vi` 的 `CSM Argument`，该子 VI 的
`matched` 输出就是方向 A 的判定；`py.Generate CSM Argument.vi` 的 `String` 输出是 Python 编出的参数字符串，
交给本方案的解码 VI 解出数据，再与声明数据比对（方向 B）。

| 编码方案 | 用例数 | 每个用例对应 |
| --- | --- | --- |
| SAFESTR（`safestr/`） | 26 | 一种字符串形态 |
| ERRSTR（`errstr/`） | 22 | 一种错误簇形态 |
| HEXSTR（`hexstr/`） | 43 | 一个数据类型 |
| API String（`api_string/`） | 35 | 一个数据类型 |

生成器 `labview/interop/gen_matrix_vies.py`，Runner `labview/interop/run_matrix_vies.py`，
VI 内嵌 Python 代码的入口 `labview/interop/check.py`（用例表与判定复用 `labview/interop/spec/py_harness.py`）。
逐用例的判定、登记的发散与 LabVIEW 侧行为见 `labview/README.md` 的「按数据类型拆分的互检矩阵」。

用例 VI 的命名把方案名写进名字（`<方案>_<数据类型>.vi`），所以四个方案间同名的数据类型不会撞名，
不需要 lvlib 承载限定名；命名规则与取舍见 `labview/README.md` 的「用例 VI 的命名」。

### 9. 回归基线

实测值按编码方案成套固化，一种编码方案一个样本模块。用例表与基线共用 `key`：

| 编码方案 | 样本模块 | 用例表 |
| --- | --- | --- |
| SAFESTR | `tests/labview_safestr_samples.py` | 输入清单在 `labview/specs/safestr_*.json` |
| ERRSTR | `tests/labview_errstr_samples.py` | 输入清单在 `labview/specs/errstr_*.json` |
| HEXSTR | `tests/labview_hexstr_samples.py` | `tests/labview_type_cases.py` |
| CSM API String | `tests/labview_api_string_samples.py` | `tests/labview_type_cases.py` + `tests/labview_api_string_cases.py` |
| variant 二进制格式 | `tests/labview_samples.py` | `labview/specs/core.json`、`wf2.json` |
| CSM 参数编解码 VI | `tests/labview_codec_samples.py` | `labview/specs/csm_codec*.json` |

`tests/` 下的测试使用这些历史基线；切换到 C 实现后，只有仍与当前 C 行为对应的基线继续适用。

## 复现步骤

在线互检矩阵：

1. 机器上装有 LabVIEW（带 AI 功能）、labview-mcp，以及 `Open Python Session` 枚举里那个版本的 CPython（3.9）。
2. 运行 `python labview/interop/bridge_install.py` 把两个桥子 VI 装到 `user.lib`：用例 VI 直接 `Call` 它们，
   而 `Call` 只认属于当前打开工程的 VI 或 `user.lib` 里安装的库 VI（Runner 启动时也会自动确保副本与仓库一致）。
3. 运行 `python labview/interop/run_matrix_vies.py`：它生成每个用例的 AIXML、逐个校验并生成 VI、运行并汇总判定。
4. 打开 `labview/labview.lvproj`：用例 VI 形如 `labview/interop/<方案>/<方案>_<数据类型>.vi`。

探针与规格：

1. 在装有 CSM 与 labview-mcp 的机器上打开 LabVIEW。
2. 修改 `labview/specs/` 下的规格文件。
3. 运行 `python labview/gen_probe.py <spec> <out.xml> <vi-name>` 或
   `python labview/gen_call_probe.py <spec> <out.xml> <vi-name>`。
4. 用 labview-mcp 的 `lvai_validate_aixml`、`lvai_generate_vi`、`lvai_run_vi_and_read_values`
   生成并运行探针，读回结果。
5. 把读回值与 Python 的输出比对。

## 实测发现的格式细节

以下细节与公开资料不一致，以实测为准：

| 项 | 实测结论 |
| --- | --- |
| SAFESTR 类型标记 | CSM VI 写出的是 `<SafeStr>`，读取时对 `<SAFESTR>` 不区分大小写 |
| 关键字表 | 除文档列出的关键字外还包含制表符 `\t`（`%09`） |
| `%` 的处理 | `%` 先转义为 `%25`，且不算关键字、不触发类型标记 |
| 安全标记 | 仅在实际发生关键字替换时才添加 |
| ERRSTR 标记 | CSM VI 写出的是 `<ErrStr>` |
| ERRSTR 的 code = 0 | 无论 `status` 为何，编码结果为空串 |
| 数值族 blob 记录的插入字节 | 插入位置在 `type_specific` 之后，而非紧跟类型码 |
| Timestamp 与 Waveform | 共用类型码 `0x54`，由子类型 `0x0006` / `0x0003` 区分 |
| Waveform 数据区 | 除 `t0/dt/Y` 外还有 error 簇与 attributes 变体两个分量 |
| 0x54 的 blob 记录 | 不含内层簇 TD |
| Boolean 的 API String | LabVIEW 编码为 `TRUE` / `FALSE`，不是 `T` / `F` |
| API String 的 String | 转义关键字但不加 `<SafeStr>` 标记 |
| API String 解码的簇字段名 | 解出的簇字段名是类型名（`Numeric` / `Boolean` / `Origin Argument String`），不是 `Type` 原型里的字段名 |
| 浮点 API String | 工程计数法 + SI 后缀，尾数 6 位小数去尾零（`0.1` → `100m`，`1e20` → `100E`） |
| 数组的 API String | 始终带 `[]` 边界，2D 用 `;` 分行（`[1,2;3,4]`） |
| 簇的 API String | 编码使用 Tag 模式并以 `{}` 包围（`{a:1;b:2}`） |

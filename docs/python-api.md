# Python 接口说明

导入根为 `csm.arguments`，运行时仅依赖 Python 标准库与包内 CSM-C-Arguments 原生库。
原生库支持 Windows x86/x64 与 Linux x64/arm64，不支持 macOS。

编解码函数一律按 LabVIEW VI 命名，一一对应，不提供别名。各类型模块的
`data_to_api_string` / `api_string_to_data` 是两个多态 VI 在该类型下的实例。

## 与 LabVIEW VI 的对应

| Python | LabVIEW |
| --- | --- |
| `SafeStr.make_string_arguments_safe` | `CSM - Make String Arguments Safe.vi` |
| `SafeStr.revert_arguments_safe_string` | `CSM - Revert Arguments-Safe String.vi` |
| `ErrorStr.convert_error_to_argument` | `CSM - Convert Error to Argument.vi` |
| `ErrorStr.convert_argument_to_error` | `CSM - Convert Argument to Error.vi` |
| `HexStr.convert_data_to_hexstr` | `CSM - Convert Data to HexStr.vi` |
| `HexStr.convert_hexstr_to_data` | `CSM - Convert HexStr to Data.vi` |
| `MassData.convert_massdata_to_argument` | `CSM - Convert MassData to Argument.vim` |
| `MassData.convert_massdata_to_argument_with_datatype` | `CSM - Convert MassData to Argument With DataType.vim` |
| `MassData.convert_argument_to_massdata` | `CSM - Convert Argument to MassData.vim` |
| `MassData.massdata_data_type_string` | `CSM - MassData Data Type String.vi` |
| `MassData.config_massdata_parameter_cache_size` | `CSM - Config MassData Parameter Cache Size.vi` |
| `MassData.massdata_parameter_status` | `CSM - MassData Parameter Status.vi` |
| `protocol.argument_type` | `CSM - Argument Type.vi` |
| `api_string.convert_data_to_api_string_arguments` | `Data To API String Arguments.vi` |
| `api_string.convert_api_string_arguments_to_data` | `Convert API String Arguments to Data(variant).vi` |

### 形参与 VI 端子的对应

| 本包形参 | VI 端子 |
| --- | --- |
| `argument_string` | `Argument String` |
| `ignore_argument_type` | `Ignore Argument Type(F)` |
| `safe_argument_string` | `Safe Argument String` |
| `force_convert` | `Force Convert (F)` |
| `variant` | `Variant` |
| `hex_string` | `HEX String` |
| `error` | `Error` |
| `argument` | `Argument` |
| `arguments` | `Arguments` |
| `data` | `data` |
| `string` | `String` |
| `lvtype` | `Type` |

`Type` 在 Python 侧改名 `lvtype`（与内置名 `type` 冲突）。

### Python 侧不同的端子

| VI 端子 | Python 处理 |
| --- | --- |
| `error in (no error)` / `error out` / `error` | 由 `ArgumentFormatError` 等异常承载 |
| `reference cluster data`（`Data To API String Arguments.vi`） | 不适用：Python 的簇类型自带字段名与字段类型 |
| `No Tag Mode(F)`（同上） | 尚未提供，簇按 Tag:Value 模式编码 |
| `Strict Label Check?(T)`（解码） | 尚未提供，簇解码按标签能否解析到字段自动选择模式 |
| `Arguments (Dup)`（`CSM - Argument Type.vi`） | 不适用：该输出只是把输入原样传出 |
| `with_type`（`convert_hexstr_to_data`） | Python 侧补充：VI 的 `Variant` 端子自带类型，Python 值不自带 |
| `attributes`（`convert_data_to_hexstr`） | Python 侧补充：variant 属性 |

## 数据类型

### `csm.arguments.datatypes`

LabVIEW 值的 Python 表示。簇一律以 NamedTuple 表示，字段名与 LabVIEW 簇元素名一致。
LabVIEW 类型的表示（类型节点 `LVType` 及各子类）在 `lv_variant`，见下文。

| 名称 | 字段 |
| --- | --- |
| `LVError` | `status: bool`、`code: int`、`source: str` |
| `LVTimestamp` | `seconds: int`、`fraction: int`（单位 2^-64 秒） |
| `LVWaveform` | `t0`、`dt`、`Y`、`error`、`attributes` |

辅助函数：`timestamp_of(value)`、`error_of(value)`、`LVTimestamp.to_datetime()`、
`LVTimestamp.from_datetime(value)`、`LVTimestamp.to_seconds()`。

`EMPTY_VARIANT_BLOB` 是空 variant（20 字节）的字节串。

## 参数编码类型标记

### `csm.arguments.protocol`

| 名称 | 说明 |
| --- | --- |
| `SAFESTR` / `ERRSTR` / `HEXSTR` / `MASSDATA` | 类型标记常量 |
| `argument_type(arguments)` | 提取 `<...>` 中的类型标记，保留大小写 |

## 编解码方式

每种编码方案一节，命名空间即方案名。LabVIEW variant 二进制格式是共用的格式层，列在最后。

### `csm.arguments.SafeStr`

| 名称 | 说明 |
| --- | --- |
| `KEYWORDS` | CSM 关键字元组，按长度降序；对应 `CSM - Keywords.vi` 的 `Keywords` |
| `KEYWORDS_PERCENT` | 关键字到 `%Hex` 形式的映射；对应同 VI 的 `Keywords (%Hex Format)` |
| `make_string_arguments_safe(argument_string, ignore_argument_type=False)` | 编码为安全字符串；发生关键字替换且未忽略标记时加 `<SafeStr>` |
| `revert_arguments_safe_string(safe_argument_string, force_convert=False)` | 还原；未带 `SAFESTR` 标记且未强制时原样返回 |

### `csm.arguments.ErrorStr`

| 名称 | 说明 |
| --- | --- |
| `convert_error_to_argument(error)` | 错误簇编码为 `<ErrStr>[Error\|Warning: code] source`；`code` 为 0 时返回空串 |
| `convert_argument_to_error(argument)` | 解码为 `datatypes.LVError`；空串返回无错误 |

### `csm.arguments.HexStr`

| 名称 | 说明 |
| --- | --- |
| `convert_data_to_hexstr(variant, lvtype=None, attributes=None)` | 编码为 `<HEXSTR>` 加十六进制串 |
| `convert_hexstr_to_data(hex_string, with_type=False)` | 解码为 Python 值；`with_type` 为 True 时返回 `(值, 类型, 属性)` |

### `csm.arguments.MassData`

格式与解析规则见 `argument-encoding.md`。`data` 是 LabVIEW 扁平化的数据字节：一维数组以
4 字节大端 U32 元素数（array Size）开头，后接大端元素；`DataType` 只是可选标签。
按当前平台与进程位数加载随包分发的 `csm_massdata` 共享核心库使用共享区域；没有对应二进制或
共享核心加载失败时使用同语义的进程内环形缓冲区，加载失败发出 `RuntimeWarning`。

| 平台 | 架构 / 位数 | 随包文件 | 最低环境 |
| --- | --- | --- | --- |
| Windows | x86（32 位进程） | `bin/win32/csm_massdata.x86.dll` | 只导入 `KERNEL32.dll`，不依赖 VC++ 运行库 |
| Windows | x64（64 位进程） | `bin/win64/csm_massdata.x64.dll` | 同上 |
| Linux | x86_64 / amd64 | `bin/linux64/libcsm_massdata.x64.so` | glibc 2.17 及以上 |
| Linux | arm64 / aarch64 | `bin/linux-arm64/libcsm_massdata.arm64.so` | glibc 2.17 及以上 |

环境变量 `CSM_MASSDATA_BACKEND` 选择后端（首次调用时确定）：

| 取值 | 行为 |
| --- | --- |
| `auto`（默认） | 有对应二进制时使用共享核心；没有对应二进制或加载失败时使用进程内环形缓冲区，加载失败发出 `RuntimeWarning` |
| `native` | 必须使用共享核心；没有对应二进制或加载失败时抛 `ArgumentFormatError` |
| `local` | 直接使用进程内环形缓冲区，不加载共享核心 |

其他取值抛 `ArgumentFormatError`。进程内环形缓冲区不具备跨进程共享能力。

| 名称 | 说明 |
| --- | --- |
| `DEFAULT_CACHE_SIZE` | 默认缓存容量 `50000000` 字节 |
| `MAX_CACHE_SIZE` | 缓存容量上限 `1073741824` 字节 |
| `MAX_ARGUMENT_LEN` | 参数字符串缓冲区上限 `256` 字节（含结尾 NUL） |
| `MAX_DATATYPE_LEN` | 数据类型标签的兼容参考长度 `128`；共享核心不据此截断或拒绝 |
| `MassDataOperation` | 读写操作状态 `(start, size, total)` |
| `convert_massdata_to_argument(data)` | 写入 LabVIEW 扁平化字节并返回 `<MassData>Start:<N>;Size:<N>` |
| `convert_massdata_to_argument_with_datatype(data, data_type)` | 写入 LabVIEW 扁平化字节并返回带 `;DataType:<T>` 的参数 |
| `convert_argument_to_massdata(argument)` | 按引用读取扁平化字节；空参数返回 `b""`，不检测覆盖 |
| `massdata_data_type_string(argument)` | 提取第一个 `DataType:` 之后、下一个 `;` 之前的文本 |
| `config_massdata_parameter_cache_size(size, reset=False)` | 配置缓存容量；`reset` 为 True 时重建数据区并归零写游标与状态 |
| `massdata_parameter_status()` | 返回 `(active_read, active_write, cache_size)` |

`data_type` 形参是 Python 侧补充：VI 的输入 `Data` 自带类型，Python 侧以字符串传入标签。

### `csm.arguments.api_string`

编码方案入口文件：pack 级两个函数定义在此。按类型分派的实现在私有包 `_api_string/`，
下表模块与函数由入口文件转出。

| 模块 | 说明 |
| --- | --- |
| `api_string.boolean` | `BOOLEAN_PAIRS`、`data_to_api_string`、`api_string_to_data` |
| `api_string.integer` | 同上两个方向 |
| `api_string.floating` | `data_to_api_string(data, precision=6)`、`api_string_to_data`、`parse(string)` 返回 `(值, 单位)` |
| `api_string.complex` | 同上两个方向 |
| `api_string.string` | String / Path / Tag / Refnum 共用的安全字符串编解码 |
| `api_string.timestamp` | `data_to_api_string(data, format_string=None)`、`api_string_to_data` |
| `api_string.enum` | `data_to_api_string(data, items)`、`api_string_to_data(string, items, prototype=0)` |
| `api_string.array` | `data_to_api_string(data, element_type)`、`api_string_to_data(string, element_type, prototype=None)` |
| `api_string.cluster` | `data_to_api_string(data, cluster_type)`、`api_string_to_data(string, cluster_type, prototype=None)` |
| `api_string.waveform` | 波形的两个方向 |
| `api_string.convert` | 按类型分派 |

统一入口：

| 名称 | 说明 |
| --- | --- |
| `convert_data_to_api_string_arguments(data, lvtype=None)` | 按类型编码；省略类型时按 `data` 推导 |
| `convert_api_string_arguments_to_data(string, lvtype=None, prototype=None)` | 按类型解码；`lvtype` 可以是 `LVType`、类型注解或原型值，`prototype` 提供空串与缺失元素的取值 |

### `csm.arguments.lv_variant`

LabVIEW variant 二进制格式。`HexStr` 与 `api_string` 的变体值都按它编解码。

格式层入口文件：公开面由 `lv_variant.py` 转出，各模块实现在私有包 `_lv_variant/`
（`lvtype` 类型模型、`typedef` 类型描述符、`blob` 完整 blob、`data` 数据区、`bounds` 边界校验），
`lv_variant.lvtype` 等路径照旧。

#### 类型模型

| 名称 | 说明 |
| --- | --- |
| `LVType` 及各子类 | 类型节点；`name` 对应 TD 的名字块 |
| `Null`、`I8`…`U64`、`SGL`、`DBL`、`CSG`、`CDB` | 定长标量类型单例 |
| `Boolean`、`String`、`Path`、`Picture`、`Refnum`、`Variant`、`TimestampType` | 其他标量类型单例 |
| `array_of(element, ndims=1, name=None)` | 数组类型 |
| `cluster_of(fields, name=None, py_type=None)` | 簇类型；`fields` 为 `(字段名, 类型)` |
| `enum_of(items, type_code=TYPE_ENUM_U16, name=None)` | 枚举类型 |
| `waveform_of(element=None, name=None)` | 波形类型 |
| `infer(value, name=None)` | 按 Python 值推导类型 |
| `resolve_annotation(annotation)` | 按类型注解推导类型 |
| `namedtuple_type(field_names)` | 按字段名构造 NamedTuple |

类型码常量以 `TYPE_` 开头（`TYPE_I32`、`TYPE_ENUM_U8`、`TYPE_WAVEFORM` 等）。

#### 编解码

| 名称 | 说明 |
| --- | --- |
| `build_blob(value, lvtype=None, attributes=None)` | 编码为完整 variant blob |
| `parse_blob(data, offset=0)` | 解析为 `Variant(类型, 数据区, 偏移, 属性, 长度)` |
| `decode_blob(data, offset=0)` | 解析并解码，返回 `(值, 类型, 属性)` |
| `encode_variant(value, lvtype=None)` | `build_blob` 的别名 |
| `split_blob(data)` | 取出根类型与数据区 |
| `blob_size(data, offset)` | 量出一个 blob 的字节数 |
| `build_td(lvtype, record=False)` / `parse_td(data, offset, record=False)` | 类型描述符编解码 |
| `td_words(lvtype)` / `words_to_bytes(words)` | TD 与 LabVIEW `type string`（I16 数组）互转 |
| `encode_data(lvtype, value)` / `decode_data(lvtype, data, offset=0)` | 数据区编解码 |
| `path_components(text)` / `components_to_path(components)` | 路径文本与 LabVIEW 路径分量互转 |

`build_td` / `parse_td` 只接受独立类型描述符。C 公共 API 未提供 TD 记录表 helper，
因此 `build_record_table` 不再导出；跟踪上游 issue
[#10](https://github.com/NEVSTOP-LAB/CSM-C-Arguments/issues/10)。

`api_string.timestamp.data_to_api_string` 的自定义格式参数与
`api_string.floating.data_to_api_string` 的非缺省精度目前由 C 公共 API 不支持，调用时抛出
`ArgumentFormatError`；分别跟踪上游 issue
[#9](https://github.com/NEVSTOP-LAB/CSM-C-Arguments/issues/9) 与
[#11](https://github.com/NEVSTOP-LAB/CSM-C-Arguments/issues/11)。

## 线程安全

- `SafeStr`、`ErrorStr`、`HexStr`、`api_string` 与 `lv_variant` 的编解码函数无运行期模块级状态，可在多个线程中并发调用。
- 类型单例与模块级常量表在导入期构造、运行期只读；`infer`、`resolve_annotation` 对标量返回共享单例，需要修改类型对象时用 `copy()` 或 `named()` 取副本。传入的 `LVType` 与 `prototype` 在调用期间不得被其他线程原地修改。
- `MassData` 后端的首次选择由锁串行化，环境变量 `CSM_MASSDATA_BACKEND` 只在进程首次调用时读取。
- `MassData` 的 `local` 后端在锁内完成单次编码、解码、配置与状态查询，容量、读写游标、状态与缓冲区不会被并发调用撕裂；引用之间仍可能相互覆盖，旧引用读取当前位置的数据，不检测覆盖。
- `MassData` 的 `native` 后端直接调用共享核心，跨线程与跨进程的并发语义由共享核心决定，Python 侧不增加跨操作锁。

## 异常

`csm.arguments.ArgumentFormatError`（继承 `ValueError`）表示参数字符串不符合所声明编码方案的格式。
所有输入校验失败都以此异常报告，不使用 `struct.error`、`TypeError`、`OverflowError` 等替代。

## 空串语义

Boolean、Integer、Float、Complex、Array、Cluster 的空串表示沿用原型值。Timestamp 的空串表示当前时间。
`convert_api_string_arguments_to_data` 与各 `api_string_to_data` 的 `prototype` 形参即原型值来源。

## 输入校验

编码与解码都先校验输入，不满足时抛 `ArgumentFormatError`（继承 `ValueError`）：

- **标量取值**：
  - 整数类型要求整数或整值浮点，且落在声明类型码的取值范围内
  - 浮点与复数类型要求实数与复数
  - 时间戳要求有限且秒数落在 int64 内
- **簇值**：NamedTuple、`dict` 与序列的字段个数必须与簇一致。缺字段、多字段、未知字段名与
  不受支持的值类型一律拒绝（不静默忽略多余的位置值）。
- **API String 数组**：值的嵌套层数必须等于数组维数，各分支维度尺寸必须一致（矩形）。
- **浮点数量级**：超出 SI 后缀范围时改用科学计数法，不截断为 0。
- **单精度收窄**：SGL 与 CSG 按 IEEE754 收窄到单精度，编码与解码都如此。
- **时间戳**：RFC3339 的时区偏移超出 `±23:59` 或加上偏移后超出 `datetime` 表示范围时拒绝。
- **variant blob**：读取范围、长度、计数、记录引用顺序、链接出的类型深度、blob 头部不变量
  （cookie、`n_roots`、`n_links`）与 `0x54` 子类型全部校验；编码返回前用 C 解码器验证输出可读。
  上游编码与解码的嵌套深度边界差异由 issue
  [#12](https://github.com/NEVSTOP-LAB/CSM-C-Arguments/issues/12) 跟踪，详见 `variant-binary-format.md`。
- **MassData**：引用前缀与字段区分大小写，`Start` / `Size` 为 u64 且落在当前缓存容量范围内；
  数据类型必须是不含 NUL 的可编码字符串；数据长度不超过缓存容量；生成的参数（UTF-8 含结尾
  NUL）不超过 256 字节，超长时拒绝且不写入。

`tests/test_robustness.py` 覆盖这些约束：任意类型码配上不合适的值，以及真实样本被截断、翻转或
随机化后，都只允许正常返回或抛 `ArgumentFormatError`。声明了极大元素个数的数据区在分配前被拒绝。

### 整数取值的方向差异

- **编码**（`data_to_api_string`）：拒绝超出声明类型范围的值，也拒绝非整数。
- **解码**（`api_string_to_data`）：不校验范围，与 `Convert API String Arguments to Data` 的实测
  行为一致。文本本身不合法时仍拒绝，不沿用 LabVIEW 的「得 0」。

### 时间戳精度

API String 的缺省 RFC3339 输出只到毫秒，HEXSTR 保留完整的 2^-64 秒。需要无损失的时间戳往返时
用 HEXSTR。

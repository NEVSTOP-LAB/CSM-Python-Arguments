# CSM 参数编码方案与文本格式

CSM 中参数与返回值统一以字符串承载。字符串的第一段可以是 `<Argument Type>` 形式的前缀，
声明该串使用的编码方案。未带前缀时按 CSM API String 处理。

## 编码方案

### SAFESTR（安全字符串）

`CSM - Make String Arguments Safe.vi` / `CSM - Revert Arguments-Safe String.vi`。

参数字符串中出现 CSM 关键字会破坏消息解析，因此把关键字替换为 `%Hex` 转义序列。

**关键字表**（来自 `CSM - Keywords.vi`，替换时先长后短）：

| 关键字 | `%Hex` | 关键字 | `%Hex` |
| --- | --- | --- | --- |
| `->\|` | `%2D%3E%7C` | `//` | `%2F%2F` |
| `->` | `%2D%3E` | `>>>>` | `%3E%3E%3E%3E` |
| `-@` | `%2D%40` | `>>>` | `%3E%3E%3E` |
| `-&` | `%2D%26` | `>>` | `%3E%3E` |
| `<-` | `%3C%2D` | `;` | `%3B` |
| 回车 `\r` | `%0D` | `,` | `%2C` |
| 换行 `\n` | `%0A` | | |
| 制表 `\t` | `%09` | | |

转换规则：

1. 先把 `%` 替换为 `%25`。
2. `%` 本身不是关键字，不触发类型标记。
3. 再按“先长后短”的顺序替换关键字。
4. 仅当第 3 步实际发生替换时，为结果加上 `<SafeStr>` 前缀。

还原规则：

- 无 `<SAFESTR>` 标记（不区分大小写）且未强制转换时，原样返回。
- 否则去掉标记（标记必须紧邻开头，只去一个），再按关键字的 `%Hex` 形式原样换回，
  最后把 `%25` 换回 `%`。先换关键字再换 `%`，因此 `%252C` 还原为 `%2C` 而不是 `,`。
- 还原只作用于关键字表与 `%25`，不做逐字节百分号解码：`%41`、`%C3%A9`、`%E4%B8%AD`、
  小写的 `%2c`、坏转义 `%zz` 都原样保留。
- 还原不裁两端空白。

### ERRSTR（错误参数）

`CSM - Convert Error to Argument.vi` / `CSM - Convert Argument to Error.vi`。

LabVIEW 错误簇是 `{status: Boolean, code: I32, source: String}`。`source` 常含回车换行，
不能直接作为参数，因此把 code 与 source 编码为可读字符串：

```text
错误：<ErrStr>[Error: error-code] error-description
警告：<ErrStr>[Warning: error-code] warning-description
```

- `status` 为 `True` 时写 `Error`，为 `False` 时写 `Warning`。
- `error-description` 按 SAFESTR 规则转义，但不再嵌套 `<SafeStr>` 标记。
- 编码不裁描述两端空白。
- `code` 为 0 时编码结果为空串，与 `status` 无关。
- `code` 超出 I32 时拒绝编码。
- `error-code` 为十进制 I32。

解码规则（对应 `CSM - Convert Argument to Error.vi`，不会报错）：

- 空串与只有空白的文本 → 无错误的空错误簇。
- 去掉开头的 `<ErrStr>` 标记（不区分大小写）后解析头部。
- 无标记与未知标记不剥离。
- 头部为 `[Kind: code]` 时：
  - `Kind` 是纯字母词、不区分大小写，非 `Warning` 即视为错误
  - `code` 前的空格可有可无、可带 `+` 号，`]` 必须紧跟数字
  - `code` 超出 I32 时按 I32 饱和
- 头部缺失或不合法时，`status` 取 True、`code` 取 0，整段文本作为 `source`。
- `source` 按 SAFESTR 规则还原，并去掉两端空白。
- 参数带 `<SAFESTR>` 标记时例外：去掉标记并还原后整段作为 `source`（不再解析头部），
  且只去尾部空白。

### HEXSTR（任意数据）

`CSM - Convert Data to HexStr.vi` / `CSM - Convert HexStr to Data.vi`。

1. 把 LabVIEW 数据转为 variant。
2. 把 variant 的内存映像（完整 blob）序列化为大写十六进制字符串。
3. 得到 `<HEXSTR>十六进制字符串`。

二进制结构见 `variant-binary-format.md`。

### MassData（共享缓冲区引用）

`CSM - Convert MassData to Argument.vim` / `CSM - Convert MassData to Argument With DataType.vim` /
`CSM - Convert Argument to MassData.vim` / `CSM - MassData Data Type String.vi`。

MassData 参数只保存数据在环形缓冲区中的位置、长度与可选类型标签，载荷是 LabVIEW 扁平化后的数据字节：

```text
<MassData>Start:<N>;Size:<N>[;DataType:<T>]
```

- 一维数组的扁平化格式以 4 字节大端 U32 元素数（array Size）开头，后接大端元素；例如 `1D DBL`
  的 `[1.5, -2.5]` 为 `00 00 00 02` + `3F F8 00 00 00 00 00 00` + `C0 04 00 00 00 00 00 00`。
- `Start` 是环形缓冲区位置，范围 `[0, 缓存容量)`，十进制无符号 64 位整数。
- `Size` 是数据字节数，不超过缓存容量，十进制无符号 64 位整数。
- `DataType` 是可选标签，共享核心不解释内容；`DataType` 标签本身不按
  `MAX_DATATYPE_LEN` 截断或拒绝。
- 前缀与字段名区分大小写；`Size` 数字之后的内容不参与解析。空参数还原为空字节。
  缺少字段、前缀不符、数字不是无符号十进制或超出 u64 都拒绝。
- 编码把数据写入缓冲区并返回当前位置；参数总长按 UTF-8 计（含结尾 NUL）不超过 256 字节，
  超长时拒绝且不写入。DataType 必须是不含 NUL 的可编码字符串，允许 `;`、`<`、`>`。
- `massdata_data_type_string` 返回第一个 `DataType:` 之后、下一个 `;` 之前的文本；找不到
  `DataType:` 时返回空串，不校验参数是否完整。
- 缓存容量范围 `1 .. 1073741824` 字节，默认 `50000000` 字节。`reset` 为 False 且容量与当前
  值相同时不切换数据区；容量不同时重建数据区并从旧写游标之后继续；`reset` 为 True 时重建
  数据区并把写游标与最近读写状态归零。旧参数读取当前位置的数据，不检测覆盖。

> [!NOTE]
> Python 侧按当前平台与进程位数加载随包分发的 `csm_massdata` 共享核心库（Windows x86/x64、
> Linux x64/arm64），读写与 LabVIEW / C / C# 共享的区域；没有对应二进制或共享核心加载失败时
> 使用同语义的进程内环形缓冲区（加载失败发出 `RuntimeWarning`，不具备跨进程共享能力）。
> Linux 共享核心最低要求 glibc 2.17。环境变量 `CSM_MASSDATA_BACKEND` 选择后端：`auto`（默认）、
> `native`（加载失败抛 `ArgumentFormatError`）、`local`（强制进程内）。
>
> 后端首次选择由锁串行化。`local` 后端在锁内完成单次编码、解码、配置与状态查询；`native`
> 后端直接调用共享核心，跨线程与跨进程的并发语义由共享核心决定。

## CSM API String 文本格式

无类型标记前缀，纯文本。支持类型与其文本形式：

| 类型 | 文本形式 |
| --- | --- |
| String / Path / Tag / Refnum | 按 SAFESTR 规则转义的安全字符串（不加标记） |
| Boolean | 真假对：`T/F`、`True/False`、`On/Off`、`Enable/Disable`、`Active/Inactive`、`valid/Invalid`、`1/0`、`Open/Close`、`Non-null/null`，不区分大小写 |
| Integer | 十进制，及 `0d`/`0x`/`0b`/`0o` 前缀、`H`/`O`/`B`/`D` 后缀、`k`/`M` 数量级 |
| Integer（范围） | 解码不校验取值是否落在声明类型的范围内，与 `Convert API String Arguments to Data` 的实测行为一致；编码会校验并拒绝越界值 |
| Float | 普通小数、科学计数法、工程数量级后缀 `Y Z E P T G M k m u n p f a z y`、特殊值 `e` `-e` `pi` `-pi` `inf` `+inf` `-inf` `NaN` |
| Float（精度） | 输出格式由 CSM-C-Arguments 决定；`api_string.floating.data_to_api_string` 只接受缺省精度 6，非缺省值抛 `ArgumentFormatError`，跟踪上游 issue [#11](https://github.com/NEVSTOP-LAB/CSM-C-Arguments/issues/11) |
| Float（范围） | 仅 SGL / DBL；扩展精度 `EXT` 与带物理单位的数值（`0x19..0x1E`）不在支持范围 |
| Float（单精度） | SGL 的编码与解码都按 IEEE754 收窄到单精度：`1/3` 编码为 `333.333343m`（DBL 为 `333.333333m`）、`0.1` 为 `100.000001m`（DBL 为 `100m`）；超出单精度范围的取值收窄为 `±inf` |
| Complex | `a +bi` / `a -bi`（虚部符号前有一个空格，与 LabVIEW 输出一致）；解码同时接受无空格的 `a+bi` / `a-bi`；实部虚部遵循 Float 格式 |
| Complex（范围） | 仅 CSG / CDB；扩展精度 `CXT` 与带物理单位的复数不在支持范围 |
| Complex（单精度） | CSG 的实部与虚部各自收窄到单精度，编码与解码都如此（LabVIEW 实测编码逐分量收窄，与 SGL 一致） |
| Timestamp | `TimeStamp_String(Format_String)`，缺省格式为 RFC3339 |
| Timestamp（时区） | RFC3339 按自带的偏移解释；带格式串的文本按 CSM-C-Arguments 规则解析 |
| Timestamp（精度） | 缺省 RFC3339 只输出毫秒，往返丢失亚毫秒精度；HEXSTR 保留完整的 2^-64 秒 |
| Timestamp（自定义输出） | C 公共 API 暂未暴露自定义输出格式；传入格式串抛 `ArgumentFormatError`，跟踪上游 issue [#9](https://github.com/NEVSTOP-LAB/CSM-C-Arguments/issues/9) |
| Enum | 枚举项文本，或 `[number][--\|__\|==][enum string]` |
| Array | `,` 分隔元素、`;` 分隔行，`[]` 为可选边界；编码时校验矩形性与嵌套层数，与二进制编码一致 |
| Array（维数） | 只支持到二维；更高维 LabVIEW 的编解码都报错，Python 同样拒绝 |
| Cluster | `Tag:Value` 模式（`:` 分隔标签与值、`;` 分隔元素、`{}` 可选边界、嵌套用 `ParentTag.ChildTag`）或无标签模式（按 `;` 顺序映射元素） |

约定：

- Boolean、Integer、Float、Complex、Array、Cluster 的空串表示沿用原型值。
- Timestamp 的空串表示当前时间。
- Integer/Float/Boolean 的值可以带前置标签（`Level:13`），标签仅用于可读性，解码时忽略。
- Float 普通值可以带单位：`1.23mA` 解析为 `1.23e-3` 加单位 `A`，`1.23 mA` 解析为 `1.23` 加单位 `mA`。
- 科学计数法下数字之后的内容一律视为单位。
- 特殊值不带单位。
- Enum 匹配不区分大小写，顺序为：完整匹配 → 正则匹配 → 子串匹配（模式非法时）。`aut` 命中
  `Autumn`，枚举项文本自身含正则元字符（`A[B]`、`Run(1)`、`C++`）时仍按字面命中。
- Cluster 的 Tag:Value 模式只写需要修改的元素，顺序无关。
- 无标签模式按顺序映射，元素不足时其余保留原型、多余时忽略。

与 LabVIEW 实测不一致的地方（Python 取上游文档化的行为或更严格的校验，详见
`labview/README.md`）：

- 非零原型配空串时 LabVIEW 返回类型默认值。
- 无法解析的标量文本 LabVIEW 返回 0 不报错。
- 一维目标配行分隔符、非数字元素等上游标为“不正确写法”的输入 LabVIEW 静默给出错误结果。
- 未识别的布尔词 LabVIEW 返回原型值。
- 枚举的 `[序号][分隔符][枚举文本]` 写法 LabVIEW 不接受。
- 无标签模式的嵌套簇 LabVIEW 按展开后的叶子顺序赋值。
- 空数组 LabVIEW 编码为空串。
- 时间戳的 `Data To API String` LabVIEW 一律输出当前时间。
- 复数文本：LabVIEW 的 `Data To API String Arguments` 输出 `a +bi` / `a -bi`，其
  `Convert API String Arguments to Data` 也只在虚部符号前有空格时正确解析实部小数部分
  （无空格写法实测实部算错）；Python 编码输出带空格的写法，解码两种写法都接受。
- CSG 解码：LabVIEW 的 `Convert API String Arguments to Data(variant).vi` 输出统一重建为
  CDB（双精度分量），不保留单精度类型；Python 侧沿用 SGL 的解码规则收窄到单精度。

## 类型标记提取

`CSM - Argument Type.vi` 提取开头 `<...>` 中的内容，保留大小写。无标记或 `<>` 时返回空串。

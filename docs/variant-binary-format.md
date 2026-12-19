# LabVIEW variant 二进制结构

`HEXSTR` 参数的载荷是 variant 的完整内存映像。本文描述该结构。全部取值均由 LabVIEW 2026
(64-bit) 实测得到，见 `labview-verification.md`。

字节序一律为**大端**（network order）。

## 完整 blob

```text
FlattenedVariant :=
    u32  cookie            ; 恒为 26 00 80 00
    u32  n_records         ; TD 记录条数
    TDRecord[n_records]    ; 记录表：子记录在前，根记录最后
    u16  n_roots           ; 恒为 1
    u16  n_links           ; 恒为 n_records - 1
    <data>                 ; 数据区，长度由根 TD 推算
    u32  n_attributes
    Attribute[n_attributes]
```

```text
Attribute := u32 name_length | name_bytes | FlattenedVariant
```

属性值本身又是一个完整 blob，可以再带属性。数据区之后即使没有属性也必须有 `n_attributes`
字段（4 字节 0）。

## 类型码

| 码 | 类型 | 数据区长度 |
| --- | --- | --- |
| `00` | Null（空 variant） | 0 |
| `01` / `02` / `03` / `04` | I8 / I16 / I32 / I64 | 1 / 2 / 4 / 8 |
| `05` / `06` / `07` / `08` | U8 / U16 / U32 / U64 | 1 / 2 / 4 / 8 |
| `09` / `0A` / `0B` | SGL / DBL / EXT | 4 / 8 / 16 |
| `0C` / `0D` / `0E` | CSG / CDB / CXT | 8 / 16 / 32 |
| `15` / `16` / `17` / `18` | 枚举 U8 / U16 / U32 / U64 | 1 / 2 / 4 / 8 |
| `19`–`1E` | 带物理单位的 SGL / DBL / EXT / CSG / CDB / CXT（未实现，编码解码都拒绝） | — |
| `21` | Boolean | 1 |
| `30` / `32` / `33` | String / Path / Pict | 变长 |
| `37` | DAQ（公开资料与 openG 枚举，本机未实测；未实现，编码解码都拒绝） | — |
| `40` | Array | 变长 |
| `50` | Cluster | 变长 |
| `53` | Variant（嵌套 blob） | 变长 |
| `54` | Waveform / Timestamp（由子类型区分） | 见下 |
| `70` | Refnum | 4 |

类型码 `≤ 0x1F` 属于数值族。

## 类型描述符（TD）

独立形式：

```text
TD :=
    u16  total_size        ; 本 TD 的总字节数（含本字段），恒为偶数
    u8   flags             ; bit6(0x40) 置位表示带名字
    u8   type_code
    <type_specific>
    [name]
```

`type_specific` 取值：

| 类型 | 内容 |
| --- | --- |
| 数值族、Boolean、Refnum | 无 |
| String / Path / Pict | `i32 size`，实测为 `FF FF FF FF`（变长） |
| 枚举 | `u16 item_count` + `item_count` 个 pstring 项名 |
| Array | `u16 ndims` + `ndims × i32 维度尺寸`（实测 `-1`）+ 元素 TD |
| Cluster | `u16 field_count` + `field_count` 个字段 TD |
| Variant | 无 |
| Waveform / Timestamp | `u16 sub_type` + 内层簇 TD |

名字为 pstring（`u8` 长度 + 内容，无结束符）。补齐规则：

- 名字 pstring 落在 TD 内的**偶数偏移**上，必要时在名字前插 1 个 `00`。
- `total_size` 恒为偶数，必要时在末尾补 1 个 `00`。

两条规则各自独立，可能同时出现。

### 子类型 0x54

| 子类型 | 含义 | 内层簇 TD |
| --- | --- | --- |
| `0x0003` | Waveform | `{t0: Timestamp, dt: DBL, Y: Array{DBL}, error: {status Boolean, code I32, source String}, attributes: Variant}`；实测独立 TD 134 字节 |
| `0x0006` | Timestamp | 4 个无名 I32 |

## blob 记录

blob 记录与独立 TD 有两条差别：

1. **数值族（`0x01..0x1F`）在 `type_specific` 之后插入 1 个 `00` 字节**，`size` 相应 +1。
   名字与补齐的位置相对独立 TD 整体后移 1 字节，因此记录长度可能为奇数。
   例：命名 I32 的独立 TD 为 `00 0A 40 03 04 6B 69 33 32 00`，记录为
   `00 0B 40 03 00 04 6B 69 33 32 00`。
2. **容器不再内联子 TD，改为 `u16` 子记录索引**：Array 为 1 个元素索引，
   Cluster 为 `field_count` 个字段索引。
3. **0x54 记录不含内层簇 TD**，`type_specific` 只有 `u16 sub_type`。

因此记录表按后序排列：子记录在前，根记录是最后一条。

## 数据区

| 类型 | 布局 |
| --- | --- |
| Null | 无 |
| 定长数值 / Boolean / Refnum / 枚举 | 大端定长 |
| String | `i32 length` + 内容字节 |
| Path | `"PTH0"` + `u32 rest_size` + `u32 component_count` + 若干 `u8 length + 内容` |
| Array | `ndims × i32 该维元素个数` + 元素顺序排列（行优先） |
| Cluster | 各字段按 TD 顺序连续排列，无对齐填充 |
| Variant | 内层完整 blob |
| Timestamp | 大端 `i64` 秒（1904-01-01T00:00:00Z 起算）+ 大端 `u64` 小数（单位 2^-64 秒） |
| Waveform | `t0(16) + dt(8) + i32 元素个数 + Y 元素 + error(1+4+4+len) + attributes(内层 blob)` |

波形（含波形数组的元素）的数据区含变长字段（`error.source` 与 `attributes`），只能按字段顺序解析，
不能按固定长度步进到下一条。

Path 的 `rest_size` 覆盖“段数 + 各段”，不含 `"PTH0"` 与自身。Windows 盘符作为第一个分量且不带冒号
（`C:\temp\a.txt` → `["C", "temp", "a.txt"]`）。

## 解析边界

数据由 LabVIEW 经 CSM 参数送进来，可能被截断或被人为构造，解析侧对每一次读取都做校验：

| 检查 | 触发条件 | 结果 |
| --- | --- | --- |
| 读取范围 | `offset + length` 超出输入字节串 | `ArgumentFormatError` |
| 长度前缀 | 负数，或超过剩余字节 | `ArgumentFormatError` |
| 计数（记录数、字段数、项数、元素个数、属性个数、路径分量数） | 负数，或按“每项至少占多少字节”折算后超出剩余字节 | `ArgumentFormatError` |
| 数组与波形元素个数 | 元素的数据区长度可能为 0 且个数非零 | `ArgumentFormatError` |
| 簇字段与元素个数 | 负数或超过剩余字节 | `ArgumentFormatError` |
| 记录引用 | 子记录下标不小于自身下标（违反后序排列） | `ArgumentFormatError` |
| 记录表链接出的类型深度 | 超过 64 层 | `ArgumentFormatError` |
| blob 头部 | cookie 不匹配、记录数为 0、`n_roots` 不为 1、`n_links` 不等于「记录数 − 1」 | `ArgumentFormatError` |
| `0x54` 子类型 | 不是 `0x0003`（Waveform）或 `0x0006`（Timestamp） | `ArgumentFormatError` |
| 嵌套深度 | 超过 64 层 | `ArgumentFormatError` |
| 属性个数 | 超过 65536 | `ArgumentFormatError` |
| 类型码 | 不在类型表中 | `ArgumentFormatError` |

计数按“每个元素至少占多少字节”折算，因此声明一个极大的计数不会变成长时间循环或大块分配。
嵌套深度按**链接出的类型**累计，而不是按递归深度。记录表用子记录下标表达嵌套。

`parse_blob`、`blob_size`、`decode_blob` 走同一套校验，嵌套 variant、波形 attributes 与
variant attributes 都经过它。`ArgumentFormatError` 继承 `ValueError`，调用方按 `ValueError`
捕获即可覆盖全部拒绝路径。合法数据的解析结果不受这些检查影响。

## 编码边界

编码侧复用同一套上限，不产出解码器读不回来的字节：

| 检查 | 触发条件 | 结果 |
| --- | --- | --- |
| 嵌套深度 | `encode_data` 与 `build_blob` 的递归深度超过 64 层 | `ArgumentFormatError` |
| variant 值 | 波形 `attributes`、变体类型值与变体属性收到的字节不是一个完整合法的 blob | `ArgumentFormatError` |
| 取值 | 与声明类型不符的值（标量、簇字段个数、序列、整数范围等） | `ArgumentFormatError` |

「编码成功」隐含「同一类型可以解码」。24 个 LabVIEW 实测样本的数据区都按原类型逐字节还原。

## 参考样本

```text
I32 = 1（无名），25 字节
26 00 80 00 | 00 00 00 01 | 00 05 00 03 00 | 00 01 00 00 | 00 00 00 01 | 00 00 00 00

Cluster{String s, I32 n} = ("AB", 1)，59 字节
26 00 80 00 | 00 00 00 03
00 0A 40 30 FF FF FF FF 01 73            [0] String 名 "s"
00 07 40 03 00 01 6E                     [1] I32 名 "n"
00 10 40 50 00 02 00 00 00 01 05 6B 63 6C 73 74   [2] Cluster，2 个字段，名 "kclst"
00 01 00 02 | 00 00 00 02 41 42 00 00 00 01 | 00 00 00 00
```

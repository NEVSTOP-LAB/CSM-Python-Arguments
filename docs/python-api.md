# Python 接口说明

导入根为 `csm.arguments`，运行时不依赖第三方库。

## 顶层模块

### `csm.arguments.SafeStr`

安全字符串（SAFESTR）编解码。

| 名称 | 说明 |
| --- | --- |
| `KEYWORDS` | CSM 关键字元组，按长度降序 |
| `KEYWORD_PERCENT` | 关键字到 `%Hex` 形式的映射 |
| `make_safe(argument, ignore_argument_type=False)` | 编码为安全字符串；发生关键字替换且未忽略标记时加 `<SafeStr>` |
| `revert(argument, force=False)` | 还原；未带 `SAFESTR` 标记且未强制时原样返回 |
| `percent_hex(text)` | 按 UTF-8 字节转 `%XX` |
| `unescape_percent(text)` | `%XX` 还原为文本 |

### `csm.arguments.ErrorStr`

错误参数（ERRSTR）编解码。

| 名称 | 说明 |
| --- | --- |
| `encode(error)` | 错误簇编码为 `<ErrStr>[Error\|Warning: code] source`；`code` 为 0 时返回空串 |
| `decode(argument)` | 解码为 `datatypes.Error`；空串返回无错误 |

### `csm.arguments.HexStr`

十六进制 variant 参数（HEXSTR）编解码。

| 名称 | 说明 |
| --- | --- |
| `encode(value, lvtype=None, attributes=None)` | 编码为 `<HEXSTR>` 加十六进制串 |
| `decode(argument, with_type=False)` | 解码为 Python 值；`with_type` 为 True 时返回 `(值, 类型, 属性)` |
| `encode_blob(raw)` | 已有的 variant blob 直接编码 |
| `decode_blob(argument)` | 只取出 blob 字节，不做数据类型解码 |

### `csm.arguments.protocol`

| 名称 | 说明 |
| --- | --- |
| `SAFESTR` / `ERRSTR` / `HEXSTR` | 类型标记常量 |
| `argument_type(argument)` | 提取 `<...>` 中的类型标记，保留大小写 |
| `split_argument_type(argument)` | 返回 `(标记, 标记之后的内容)` |
| `is_argument_type(argument, expected)` | 不区分大小写地比较标记 |
| `with_argument_type(marker, body)` | 拼接标记与内容 |

### `csm.arguments.datatypes`

| 名称 | 字段 |
| --- | --- |
| `Error` | `status: bool`、`code: int`、`source: str` |
| `Timestamp` | `seconds: int`、`fraction: int`（单位 2^-64 秒） |
| `Waveform` | `t0`、`dt`、`Y`、`error`、`attributes` |

辅助函数：`timestamp_of(value)`、`error_of(value)`、`Timestamp.to_datetime()`、
`Timestamp.from_datetime(value)`、`Timestamp.to_seconds()`。

`EMPTY_VARIANT_BLOB` 是空 variant（20 字节）的字节串。

## `csm.arguments.variant`

LabVIEW variant 二进制格式。

### 类型模型

| 名称 | 说明 |
| --- | --- |
| `LVType` 及各子类 | 类型节点；`name` 对应 TD 的名字块 |
| `Null`、`I8`…`U64`、`SGL`、`DBL`、`EXT`、`CSG`、`CDB`、`CXT` | 定长标量类型单例 |
| `Boolean`、`String`、`Path`、`Picture`、`Refnum`、`Variant`、`TimestampType` | 其他标量类型单例 |
| `array_of(element, ndims=1, name=None)` | 数组类型 |
| `cluster_of(fields, name=None, py_type=None)` | 簇类型；`fields` 为 `(字段名, 类型)` |
| `enum_of(items, type_code=TYPE_ENUM_U16, name=None)` | 枚举类型 |
| `waveform_of(element=None, name=None)` | 波形类型 |
| `infer(value, name=None)` | 按 Python 值推导类型 |
| `resolve_annotation(annotation)` | 按类型注解推导类型 |
| `namedtuple_type(field_names)` | 按字段名构造 NamedTuple |

类型码常量以 `TYPE_` 开头（`TYPE_I32`、`TYPE_ENUM_U8`、`TYPE_WAVEFORM` 等）。

### 编解码

| 名称 | 说明 |
| --- | --- |
| `build_blob(value, lvtype=None, attributes=None)` | 编码为完整 variant blob |
| `parse_blob(data, offset=0)` | 解析为 `Variant(类型, 数据区, 偏移, 属性, 长度)` |
| `decode_blob(data, offset=0)` | 解析并解码，返回 `(值, 类型, 属性)` |
| `encode_variant(value, lvtype=None)` | `build_blob` 的别名 |
| `split_blob(data)` | 取出根类型与数据区 |
| `blob_size(data, offset)` | 量出一个 blob 的字节数 |
| `build_td(lvtype, record=False)` / `parse_td(data, offset, record=False)` | 类型描述符编解码 |
| `build_record_table(lvtype)` | 生成 blob 记录表 |
| `td_words(lvtype)` / `words_to_bytes(words)` | TD 与 LabVIEW `type string`（I16 数组）互转 |
| `encode_data(lvtype, value)` / `decode_data(lvtype, data, offset=0)` | 数据区编解码 |
| `path_components(text)` / `components_to_path(components)` | 路径文本与 LabVIEW 路径分量互转 |

## `csm.arguments.api`

CSM API String 文本编解码。每个类型一个模块，模块内提供 `encode` / `decode`。

| 模块 | 说明 |
| --- | --- |
| `api.boolean` | `BOOLEAN_PAIRS`、`encode`、`decode` |
| `api.integer` | `encode`、`decode` |
| `api.floating` | `encode(value, precision=6)`、`parse(text)` 返回 `(值, 单位)`、`decode` |
| `api.complex` | `encode`、`decode` |
| `api.string` | String / Path / Tag / Refnum 共用的安全字符串编解码 |
| `api.timestamp` | `encode(value, format_string=None)`、`decode(text, format_string=None)` |
| `api.enum` | `encode(index, items)`、`decode(text, items, prototype=0)` |
| `api.array` | `encode(value, element_type)`、`decode(text, element_type, prototype=None)` |
| `api.cluster` | `encode(value, cluster_type)`、`decode(text, cluster_type, prototype=None)` |
| `api.waveform` | 波形的 `encode` / `decode` |
| `api.convert` | 分派入口 |

统一入口：

| 名称 | 说明 |
| --- | --- |
| `to_api_string(value, lvtype=None)` | 按类型编码；省略类型时按值推导 |
| `from_api_string(text, target, prototype=None)` | 按类型解码；`target` 可以是 `LVType`、类型注解或原型值 |

## 异常

`csm.arguments.ArgumentFormatError`（继承 `ValueError`）表示参数字符串不符合所声明编码方案的格式。

## 空串语义

Boolean、Integer、Float、Complex、Array、Cluster 的空串表示沿用原型值；Timestamp 的空串表示当前时间。
`from_api_string` 与各 `decode` 的 `prototype` 参数即原型值来源。

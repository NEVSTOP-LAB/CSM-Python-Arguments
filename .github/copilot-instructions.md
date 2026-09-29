# CSM-Python-Arguments 约定

## 目录结构/版本管理

- **临时文件目录**：生成的临时文件放在 `.tmp/` 目录下, 不提交到版本控制系统
- **pr留言**：每完成一个阶段（一批提交）后，用 `gh pr status` 检查当前分支是否有关联的 open PR；若有关联，用 `gh pr comment` 留言本阶段修改的背景、内容与关键决策，并用 `gh pr edit --body-file` 总结 PR 修改描述
- **issue创建**：创建issue时，添加适当的标签以便分类和跟踪; 复杂问题中，需要有checkbox列表跟踪任务完成情况
- **issue留言**：如果上下文了解到是在处理issue，每完成一个阶段，在 issue 中留言相关的背景、内容与关键决策
- **修改前同步认知**：在进行修改前，确认是否完全理解需求，如果不清楚，采访用户直到理解全部的细节

## 命名

### 命名空间与模块

- 编解码方案各有一个命名空间，名字即方案名：
  `SafeStr`（SAFESTR）、`ErrorStr`（ERRSTR）、`HexStr`（HEXSTR）、`api_string`（CSM API String）、`lv_variant`（LabVIEW variant 二进制格式）。
- 包与模块名小写加下划线：`api_string`、`lv_variant`、`datatypes`、`protocol`、`errors`、`lv_variant/lvtype.py`。
- 打包方式的入口是 `src/csm/arguments/<方案>.py`（`SafeStr.py`、`ErrorStr.py`、`HexStr.py`、`api_string.py`），pack 级函数定义在入口文件里。
- API String 的类型多，类型模块放在私有包 `_api_string/`，按数据类型分模块：`boolean`、`integer`、`floating`、`complex`、`string`、`timestamp`、`enum`、`array`、`cluster`、`waveform`、`convert`；由入口文件转出，`api_string.boolean` 等路径照旧。
- 命名空间名不与形参名重复：VI 端子 `Variant` 对应的形参名为 `variant`，方案命名空间因此叫 `lv_variant`。

### LabVIEW 侧的类型与值对象

- LabVIEW 侧的名称带 `lv` 标记：命名空间与模块用小写 `lv_`（`lv_variant`），类用 `LV` + PascalCase。
- 类型节点在 `lv_variant/lvtype.py`：`LVType`、`LVNull`、`LVNumeric`、`LVBoolean`、`LVRefnum`、`LVString`、`LVEnum`、`LVArray`、`LVCluster`、`LVVariant`、`LVTimestamp`、`LVWaveform`。
- LabVIEW 值的表示在 `datatypes`：`LVError`、`LVTimestamp`、`LVWaveform`。
- 类型单例用 LabVIEW 类型名本身：`Null`、`I8`…`U64`、`SGL`、`DBL`、`EXT`、`CSG`、`CDB`、`CXT`、`Boolean`、`String`、`Path`、`Picture`、`Refnum`、`Variant`、`TimestampType`。同名的 `LV*` 类是节点类型，无前缀名是该类型的默认实例，不是别名。
- 类型码常量用 `TYPE_` 前缀（`TYPE_I32`、`TYPE_ENUM_U8`、`TYPE_WAVEFORM`），子类型常量用 `SUBTYPE_` 前缀（`SUBTYPE_WAVEFORM`、`SUBTYPE_TIMESTAMP`）。

### 函数与形参

- 公共函数名与 LabVIEW VI 名逐字对应，不加前缀、不留别名：`make_string_arguments_safe`、`revert_arguments_safe_string`、`convert_error_to_argument`、`convert_argument_to_error`、`convert_data_to_hexstr`、`convert_hexstr_to_data`、`argument_type`、`convert_data_to_api_string_arguments`、`convert_api_string_arguments_to_data`。
- 每个类型模块导出方向相反的两个函数：`data_to_api_string` / `api_string_to_data`，对应两个多态 VI 在该类型下的实例。
- 形参名对齐 VI 端子：`argument_string`、`safe_argument_string`、`ignore_argument_type`、`force_convert`、`hex_string`、`error`、`argument`、`arguments`、`data`、`string`、`lvtype`、`variant`。
- VI 的 `Type` 端子在 Python 侧记为 `lvtype`（避开内置 `type`）；`error in` / `error out` 不由形参承载，失败时抛 `ArgumentFormatError`。
- 模块级常量用大写加下划线（`KEYWORDS`、`BOOLEAN_PAIRS`、`EMPTY_VARIANT_BLOB`、`MAX_NESTING`），模块内私有函数与辅助常量用前导下划线（`_split_argument_type`、`_TRUE_WORDS`）。

## 其他约定

- 命名空间的公开面写进所属包的 `__all__`。
- 最低 Python 3.9，运行时只用标准库。
- 编码与解码共用同一套校验，「编码成功」隐含「同一类型可以解码」；所有拒绝路径抛 `ArgumentFormatError`（继承 `ValueError`）。
- 流程与扩展位置见 `CONTRIBUTING.md`，LabVIEW 实测结论见 `labview/MEASUREMENTS.md`，仓库内部经验见 `.github/memory/README.md`。

# CSM-Python-Arguments 约定

## 命名

### 命名空间与模块

- 编解码方案各有一个命名空间，名字即方案名：
  `SafeStr`（SAFESTR）、`ErrorStr`（ERRSTR）、`HexStr`（HEXSTR）、`MassData`（MassData）、`api_string`（CSM API String）、`lv_variant`（LabVIEW variant 二进制格式）。
- 包与模块名小写加下划线：`api_string`、`lv_variant`、`datatypes`、`protocol`、`errors`、`_lv_variant/lvtype.py`。
- 编码方案的入口是 `src/csm/arguments/<方案>.py`（`SafeStr.py`、`ErrorStr.py`、`HexStr.py`、`MassData.py`、`api_string.py`、`lv_variant.py`），pack 级函数与公开面在入口文件里，实现下沉到同目录的私有包。
- API String 的类型多，类型模块放在私有包 `_api_string/`：
  - 按数据类型分模块：`boolean`、`integer`、`floating`、`complex`、`string`、`timestamp`、`enum`、`array`、`cluster`、`waveform`、`convert`
  - 由入口文件转出，`api_string.boolean` 等路径照旧
- variant 二进制格式的模块放在私有包 `_lv_variant/`：
  - 按职责分模块：`lvtype`、`typedef`、`blob`、`data`、`bounds`
  - 由入口文件转出，`lv_variant.lvtype` 等路径照旧
- MassData 引用格式与存储适配放在私有包 `_massdata/`：
  - 按职责分模块：`reference`、`store`、`native`、`backend`
  - 随包二进制放在 `_massdata/bin/<平台>/`，`native` 只按当前平台与进程位数加载包内对应文件；无匹配二进制时使用同语义的进程内环形缓冲区
  - 上游 `main` 分支的二进制由 `.github/workflows/update-massdata-binaries.yml` 监控，变化时更新四个平台文件并把 `pyproject.toml` 的 patch 版本加一提 PR；上游缺少文件时告警并跳过
- 命名空间名不与形参名重复：VI 端子 `Variant` 对应的形参名为 `variant`，方案命名空间因此叫 `lv_variant`。

### LabVIEW 侧的类型与值对象

- LabVIEW 侧的名称带 `lv` 标记：命名空间与模块用小写 `lv_`（`lv_variant`），类用 `LV` + PascalCase。
- 类型节点在 `_lv_variant/lvtype.py`：`LVType`、`LVNull`、`LVNumeric`、`LVBoolean`、`LVRefnum`、`LVString`、`LVEnum`、`LVArray`、`LVCluster`、`LVVariant`、`LVTimestamp`、`LVWaveform`。
- LabVIEW 值的表示在 `datatypes`：`LVError`、`LVTimestamp`、`LVWaveform`。
- 类型单例用 LabVIEW 类型名本身：`Null`、`I8`…`U64`、`SGL`、`DBL`、`EXT`、`CSG`、`CDB`、`CXT`、`Boolean`、`String`、`Path`、`Picture`、`Refnum`、`Variant`、`TimestampType`。同名的 `LV*` 类是节点类型，无前缀名是该类型的默认实例，不是别名。
- 类型码常量用 `TYPE_` 前缀（`TYPE_I32`、`TYPE_ENUM_U8`、`TYPE_WAVEFORM`），子类型常量用 `SUBTYPE_` 前缀（`SUBTYPE_WAVEFORM`、`SUBTYPE_TIMESTAMP`）。

### 函数与形参

- 公共函数名与 LabVIEW VI 名逐字对应，不加前缀、不留别名：`make_string_arguments_safe`、`revert_arguments_safe_string`、`convert_error_to_argument`、`convert_argument_to_error`、`convert_data_to_hexstr`、`convert_hexstr_to_data`、`convert_massdata_to_argument`、`convert_massdata_to_argument_with_datatype`、`convert_argument_to_massdata`、`massdata_data_type_string`、`config_massdata_parameter_cache_size`、`massdata_parameter_status`、`argument_type`、`convert_data_to_api_string_arguments`、`convert_api_string_arguments_to_data`。
- 每个类型模块导出方向相反的两个函数：`data_to_api_string` / `api_string_to_data`，对应两个多态 VI 在该类型下的实例。
- 形参名对齐 VI 端子：`argument_string`、`safe_argument_string`、`ignore_argument_type`、`force_convert`、`hex_string`、`error`、`argument`、`arguments`、`data`、`data_type`、`reset`、`string`、`lvtype`、`variant`。
- VI 的 `Type` 端子在 Python 侧记为 `lvtype`（避开内置 `type`）。
- `error in` / `error out` 不由形参承载，失败时抛 `ArgumentFormatError`。
- 模块级常量用大写加下划线（`KEYWORDS`、`BOOLEAN_PAIRS`、`EMPTY_VARIANT_BLOB`、`MAX_NESTING`），模块内私有函数与辅助常量用前导下划线（`_split_argument_type`、`_TRUE_WORDS`）。

## 并发

- 编解码入口保持无状态；模块级共享对象在导入期构造，运行期只读，进程级延迟单例用锁串行化。
- 传入的 `LVType` 与原型值按只读处理，库函数不原地修改。
- MassData 共享空间的并发语义由共享核心上游决定，`native` 后端不加跨操作锁；`local` 后端只保证单次操作内部状态一致。
- 多线程回归用例放在 `tests/test_concurrency.py`。

## 其他约定

- 命名空间的公开面写进所属包的 `__all__`。
- 最低 Python 3.8，运行时只用标准库。
- 编码与解码共用同一套校验，「编码成功」隐含「同一类型可以解码」。
- 所有拒绝路径抛 `ArgumentFormatError`（继承 `ValueError`）。
- CI 与发布工作流固定 `ubuntu-24.04`；`ubuntu-latest` 已滚到 26.04，`actions/setup-python` 没有 Python 3.8/3.9 的 26.04 构建。
- 流程与扩展位置见 `CONTRIBUTING.md`，LabVIEW 实测结论见 `labview/README.md`，仓库内部经验见 `.github/memory/README.md`。

# 贡献指南

## 环境

- Python 3.8 及以上。
- 运行时使用标准库、ctypes 与包内 CSM-C-Arguments / CSM-MassData 原生库，开发与测试需要 `pytest`。
- 原生库支持 Windows x86/x64 与 Linux x64/arm64；macOS 和其他架构不在支持范围。
- `src/csm/arguments/_c_native/bin/` 中的二进制来自 CSM-C-Arguments 上游；`.github/workflows/update-c-arguments-binaries.yml` 定期同步 `lib/` 中的主库与 MassData 依赖、来源提交和上游版本。

```bash
python -m venv .venv
.venv/Scripts/activate        # Linux / macOS: source .venv/bin/activate
pip install -e .[dev]
```

不安装也可以直接跑测试：`tests/conftest.py` 会把 `src` 加入导入路径。

## 测试

```bash
python -m pytest
```

测试按两类文件组织：

| 文件 | 内容 |
| --- | --- |
| `tests/test_safestr.py`、`test_errorstr.py`、`test_hexstr.py`、`test_massdata.py`、`test_api_string.py` | 按**编码方案**分组的回归测试，每个文件里再按数据类型参数化 |
| `tests/labview_*_samples.py` | 按编码方案成套的 LabVIEW 实测基线，改动前先确认基线本身是否需要更新 |
| `tests/test_robustness.py`、`test_variant_codec.py`、`test_variant_bounds.py`、`test_type_coverage.py`、`test_enum_matching.py`、`test_review_*.py`、`test_concurrency.py` | 专项测试：输入校验与解析边界、variant 字节级样本、类型覆盖清单、枚举匹配、评审项回归、多线程并发调用 |
| `tests/labview_type_cases.py`、`labview_api_string_cases.py` | 用例表：前者是 HEXSTR 与 API String 共用的类型矩阵，后者是 API String 的文本形式 |
| `tests/test_interop_harness.py` | 在线互检判定逻辑的测试：用实测基线驱动 `labview/interop/spec/py_harness.py`，两个方向逐用例校验 |
| `tests/test_interop_matrix.py` | 用例矩阵的自检：逐用例跑 AIXML 接线一致性（每个线名恰好一个生产者）、临时文件名与判定入口 |

新增数据类型或编码方案时，先在 `labview/` 加规格、跑出实测值，再更新基线与测试。

## LabVIEW 验证

`labview/` 提供两个探针生成脚本，输入 JSON 规格、输出 AIXML：

```bash
python labview/gen_probe.py <spec.json> <out.xml> <vi-name>
python labview/gen_call_probe.py <spec.json> <out.xml> <vi-name>
python labview/gen_roundtrip_specs.py <out.json>
python labview/interop/spec/gen_interop_vies.py labview/interop/probes [<python-exe>]
```

`spec/gen_interop_vies.py` 按同一批规格生成 `interop_a.xml` / `interop_b.xml`，对应
`labview/interop/spec/` 下两张规格驱动的互检 VI：每个用例一条链路，LabVIEW 侧做本编码方案的
编解码，判定由同目录的 `py_harness.py` 给出（经 `System Exec.vi` 调用）。

`labview/interop/` 下另有一套按「编码方案 × 数据类型」拆分的用例 VI（生成器
`gen_matrix_vies.py`、Runner `run_matrix_vies.py`、判定入口 `check.py`），每个用例一个 VI，
同一 VI 里接两个方向，详见 `labview/README.md` 的「按数据类型拆分的互检矩阵」。
用例 VI 直接 `Call` `labview/templates/` 的两个 Python 桥子 VI，而 `Call` 只认 `user.lib` 里安装的库 VI，
所以先跑一次 `python labview/interop/bridge_install.py` 把它们装进 `user.lib`（Runner 启动时也会自动确保）。

生成物写到 `labview/interop/probes/`（不纳入版本管理），再用 labview-mcp 校验、生成并运行探针 VI，
把读回的值与 Python 输出比对。方法与结论见 `docs/labview-verification.md`。

`labview/specs/` 下的输入分两类：

- SAFESTR / ERRSTR 输入手工维护。
- `safestr_roundtrip.json`、`errstr_roundtrip.json`、`hexstr_*.json`、`api_*.json` 由
  `gen_roundtrip_specs.py` 生成，类型表在 `tests/labview_type_cases.py`，API String 文本用例表在
  `tests/labview_api_string_cases.py`。

## 代码约定

- Python 3.8 兼容：不使用 `X | Y` 注解、`match` 语句与内置泛型注解。
- 依赖仅限标准库。
- 新增依赖需要在 `pyproject.toml` 中声明并说明理由。
- 公共函数使用中文 NumPy 风格 docstring，写明参数、返回值与异常。
- 注释与文档只描述当前契约与行为事实。
- 编解码逻辑委托给 CSM-C-Arguments；Python 层只维护 ctypes ABI 适配与 LabVIEW/Python 类型转换，不添加平行的 Python codec。

## 提交与分支

- 在 feature 分支上开发，不直接提交到 `main`。
- 每个独立的功能点或修复单独提交，提交前保证测试全绿。
- 文档与代码同步更新：涉及格式或接口的改动，同时更新 `docs/` 与 `README.md`。

## 常见扩展位置

| 需求 | 位置 |
| --- | --- |
| 新增 LabVIEW 基本类型 | `src/csm/arguments/_lv_variant/lvtype.py`、`_lv_variant/data.py`、`_api_string/convert.py` |
| 新增编码类型标记 | `src/csm/arguments/protocol.py` 与同目录新增模块 |
| 新增 variant 二进制格式规则 | `src/csm/arguments/_lv_variant/` 下对应模块（入口 `lv_variant.py`） |
| 新增 API String 文本规则 | `src/csm/arguments/_api_string/` 下对应模块（入口 `api_string.py`） |
| MassData 引用格式、缓存、共享核心适配或 `bin/` 平台二进制 | `src/csm/arguments/_massdata/` 下对应模块（入口 `MassData.py`） |
| 补充实测样本 | `tests/labview_*_samples.py` 与 `labview/specs/` |

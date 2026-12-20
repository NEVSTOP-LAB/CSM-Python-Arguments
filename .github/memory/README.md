# 记忆

写给之后接手这个仓库的自己：会重复踩的坑、改动时必须同步的东西。不重复 `docs/` 里已写明的契约。

## 权威来源顺序

1. **LabVIEW 2026 (64-bit) 上的真实运行结果** —— 最高。
2. 文件里的字节（variant 类型描述符与内存映像）。用 pylabview 读，不需要 LabVIEW 在跑。
3. `tests/labview_*.py` 里的实测样本。
4. 公开文档与实现者的描述 —— **最低**。

本项目实测与文档不一致的地方有十余处（标记大小写、关键字表含 `\t`、`%` 的处理、ERRSTR `code=0`、浮点工程计数法、单精度收窄、枚举匹配顺序），全部记在 `labview/README.md`。**新结论一律先实测、再写进该文件、最后才落到 `docs/`。**

拿不到实测时，在文档里标注「未单独实测」，不要当成已确认。

## 改动时必须一起动的东西

| 改了 | 必须一起 |
| --- | --- |
| `_lv_variant/` 的编解码 | `test_variant_codec.py` 里 24 个实测样本的字节级断言全绿 |
| `api_string.py` 与 `_api_string/` 的文本格式 | `labview/README.md` 的对应表与 `tests/labview_api_string_samples.py` |
| `MassData.py`、`_massdata/` 的引用格式/缓存/加载逻辑或 `_massdata/bin/` 平台二进制 | `docs/argument-encoding.md`、`docs/python-api.md`、`README.md`、`tests/test_massdata.py` |
| 新增或移除支持的类型码 | `docs/` 的支持范围、`README.md` 的支持范围、`test_type_coverage.py` 的清单 |
| 任何拒绝路径 | 抛 `ArgumentFormatError`（继承 `ValueError`），不用 `struct.error` / `TypeError` / `OverflowError` 替代 |
| `conftest.py` 的会话时区 | `tests/labview_api_string_samples.py` 里带格式串的时间样本在 UTC+8 录制 |

## 铁律

- 函数名与 LabVIEW VI 名逐字对应，**不留别名**。
- 形参名对齐 VI 端子（`Type` 端子记为 `lvtype`）。
- 编解码命名空间按编码方案命名：`SafeStr` / `ErrorStr` / `HexStr` / `MassData` / `lv_variant` / `api_string`。
- LabVIEW 侧的类型与值对象都带 `lv` 前缀：`lv_variant` 下的 `LVType` 及各类型节点、`datatypes` 下的 `LVError` / `LVTimestamp` / `LVWaveform`。
- 同一类型在各层都导出 `data_to_api_string` / `api_string_to_data`。
- 最低 Python 3.8，只用标准库（无 `X | Y`、无 `match`）。
- 「编码成功」必须隐含「同一类型可以解码」：编码器与解码器共用嵌套上限与校验。
- 模块级共享状态在导入期构造、运行期只读；延迟初始化的进程级单例用锁串行化。MassData 共享空间的并发由共享核心上游决定，Python 侧不加跨操作锁。

## 评审节奏

按多轮评审准备：自动化评审每轮都会在**未改动的代码**里再发现一批问题（实测三轮分别 10、9、5 项）。

- 行内线程只落在 diff 行上。
- 「此前遗漏」这类没有行内线程的意见要写在 PR 的 issue comment 里，否则无处可回。

## 提交前

```bash
python -m pytest        # 1861 passed, 7 skipped
```

## 测试环境

- CI 跑 3.8 – 3.13（`ci.yml` 的矩阵）与一次分发包构建校验。
- CI 与发布工作流固定 `ubuntu-24.04`：`ubuntu-latest` 已滚到 26.04，`actions/setup-python` 没有 Python 3.8/3.9 的 Ubuntu 26.04 构建。
- `conftest.py` 把会话时区固定为 `CST-8`。带格式串的时间文本按本机时区解释，而实测样本在 UTC+8 录制：
  不固定时区，`test_documented_formats_match_labview[ts_02]` 在 UTC runner 上必红、在 UTC+8 上必绿。
- 时区名写 POSIX 形式的 `CST-8`：Windows 的 CRT 认不出 `Asia/Shanghai` 这类时区名（实测把它算成 +1 时）。
- Windows 没有 `time.tzset`，且 CRT 会缓存 `TZ`，要显式调 `ucrtbase._tzset()` 才重读；
  因此固定时区后要回读一次偏移确认生效。
- MassData 的随包二进制取自上游 `Dev_2026Q4`：Windows x86/x64 与 Linux x64/arm64；当前平台会加载
  `_massdata/bin/` 中对应文件，`tests/test_massdata.py` 在 Windows x64 用包内 `csm_massdata.x64.dll`
  全绿；尚未单独用 LabVIEW 探针实测。
- 随包 Linux 共享库在 manylinux2014 容器构建，GLIBC 基线 2.17；Windows DLL 静态链接 C 运行时，
  只导入 `KERNEL32.dll`。`tests/test_massdata.py` 有对应回归断言，CI 的 `glibc-compat` job 在
  manylinux2014 容器里加载随包 `.so`。
- 共享核心加载失败时 `backend._select_store` 默认回退 `LocalStore` 并发 `RuntimeWarning`；
  `CSM_MASSDATA_BACKEND` 取 `auto`（默认）/ `native`（失败抛错）/ `local`（强制进程内）。
- MassData 载荷是 LabVIEW 扁平化字节：一维数组为 4 字节大端 U32 元素数（array Size）+ 大端元素
  （`1D DBL` 为 `>I` + 若干 `>d`）；`DataType` 只是标签，示例与测试勿写成无前缀的裸数组字节。
- `.github/workflows/update-massdata-binaries.yml` 每日检查上游 `main` 的四个二进制；变化时更新
  `_massdata/bin/`、把 `pyproject.toml` 的 patch 版本加一并自动提 PR；上游缺少任一文件时告警并跳过。

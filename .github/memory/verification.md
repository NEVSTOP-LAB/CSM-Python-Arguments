# 实测与自查

## LabVIEW 实测怎么做

1. 用例写成 spec JSON：
   - `constants` 声明输入常量与类型
   - `outputs` 声明要读回的端子
   - 要读错误簇时加 `{"name": "error", "type": "cluster{bool.status,int32.code,string.source}", "raw": true}`
2. `python labview/gen_call_probe.py labview/specs/<name>.json labview/interop/probes/_<name>.xml <vi-name>`
3. `lvai_generate_vi` 把 AIXML 转成 VI，`lvai_run_vi_and_read_values` 运行并读回。
4. 结论写进 `labview/README.md`：**输入、输出、由此得到的结论**，让下一个能复核，而不只是记一句「实测通过」。

spec、生成脚本与生成出的探针 VI 提交。`labview/interop/probes/` 是中间产物，已忽略；**归档的探针 VI 在 `labview/interop/_backup/`**（`labview/README.md` 里的实测样本就是它们跑出来的）。

### 陷阱

- 要在读回的值里看 VI 自己的 `error out`：**`errorCode` 是助手自己的，不是被测 VI 的**，一个「成功」的调用完全可能对应被测 VI 报错。
- 读数组、簇、数值要用以值读取为目的的入口，不要用只返回字符串的那个。
- AIXML 类型语法没有复数类型（`complex single` / `complex double` / `csg` / `cdb` 都被 `Constant` 拒绝），CSG 无法用探针送出常量，见 issue #3。
- 枚举类型写作 `uint8{标签,标签}`，标签可含正则元字符。
- 放完注释要看渲染图：它是唯一能看见注释是否被裁掉、是否压在结构上的手段。
- **线名（`端子:线名` 里的线名）不能含空格**：`Control Name:python code` 会报 `Contains unwired or bad terminal`，改用一个无空格的常量线名即可。端子名本身可以含空格（`error in (no error)` 正常）。
- 没有输入端子的元素**不要写 `inputs=""`**：`Temporary Directory` 写了会报 `Object terminal not found for input: :`。
- **`Equal?` 在 AIXML 里不能比较簇**（`The type of the source is cluster of 3 elements. The type of the sink is boolean.`）；比较标量、字符串、变体正常。要比较簇只能在框图外做，或改比字符串形态。
- 各 VI 的 error 端子名不统一，得逐个查：`Convert API String Arguments to Data(variant).vi` 是 `error`，`Data To API String Arguments.vi` / `Convert HexStr to Data.vi` 是 `error out`，而 `Make String Arguments Safe` / `Revert Arguments-Safe String` / `Convert Error↔Argument` / `Convert Data to HexStr` **没有** error 端子，error 线不能串过它们。
- 规格里 `literal: true` 的常量值是 **LabVIEW 转义写法**（`a\0Ab` 是含换行的字符串），不能再按普通字符串做反斜杠双写；只有普通值才双写反斜杠并写 `\0A` 表示换行。
- AIXML 的 `Call` 只认**属于当前打开工程的 VI**（`lvai_describe_vi` 的 `owningProjectName` 非空），或 **`user.lib` 里安装的库 VI**。仓库里的子 VI 只在磁盘上时：`ValidateAIXML` 可能通过，但 `ConvertAIXMLToVI`（存盘）报 `Error 53`；裸文件名、绝对路径、`库.lvlib:VI.vi` 三种写法一样，`lvai_open_file` 打开它、把它运行一次、把库挂进一份工程副本都不解决。工程归属还是**运行时状态**：换一份打开的工程副本后，原本能解析的 VI 立刻变 53。
- 要直接 `Call` 自己的子 VI，就把它装进 `user.lib`（`labview/interop/bridge_install.py` 的做法）：装完**裸名**可用（`py.Check CSM Argument.vi`），不必重启 LabVIEW；但**库限定名不行**（`CSM Python Bridge.lvlib:py.Check CSM Argument.vi` 仍报 53）——CSM 自己的库是限定名可行，两者的登记方式不同，所以定了装到 user.lib 的方案后要实测两种写法再定。
- 调不能装进 user.lib 的子 VI，用 `Open VI Reference`（路径常量）→ `Invoke Node`(`Ctrl Val.Set`, `type="{LV.VI}"`) → `Invoke Node`(`Run VI`) → `Close Reference`；读回结果用 `Ctrl Val.Get All`（**没有 `Ctrl Val.Get`**）或让被调 VI 把结果写进文件。
- LabVIEW 会把「自动加进工程」的条目写回 `.lvproj`：在 LabVIEW 里开过工程并新建/打开过 VI 之后，`git status` 可能出现工程文件被改（多出探针 VI 条目、自己加的库条目被覆盖）。改动工程后必须重新核对这个文件。
- LabVIEW 的 "Save changes before closing?" 对话框**没有可枚举的原生按钮**（`EnumChildWindows` 拿不到 `Button`），点不了；用 `WM_CLOSE` 发给对话框可以关掉（等于 Cancel）。
- 同一个 LabVIEW 实例里反复切工程 + 跑生成探针，会把 lvai 服务弄成 `Error 1018 / Unspecified error / Method Name: Get Errors`——连最小 AIXML 都校验不过，这是 LabVIEW 侧实例的状态问题，只能重启 LabVIEW。
- 同一个 VI 已在内存里时 `ConvertAIXMLToVI` 报 `Error 1357`；`lvai_close_vi` 需要 VI 属于活动工程且面板可见，不一定能用，改用 `RunVIAndReadValues` 读（它只开引用、不占路径）或在新的路径名下生成。
- 跨语言传数据用临时文件时，两侧的临时目录要一致（LabVIEW `Temporary Directory` ↔ Python `tempfile.gettempdir()`），Python 侧写文件用「临时名 + `os.replace`」，调用方在运行前把文件写成哨兵值，避免读到写一半的内容或读到上一轮的结论。
- LabVIEW 弹出模态窗口（例如内部告警 `TD80ReadWrite.cpp`）期间 **lvai 服务不可达**，所有 RPC 报 `Could not find a port serving lvai.LVAI`（表现为整组用例 `stage: run` 且没有值）。用 P/Invoke `EnumWindows` 找窗口 + `PostMessage(WM_CLOSE)` 关掉即恢复；`-File` 跑的 PS 脚本里写死的中文会被按 ANSI 解码，标题要作为参数从命令行传。
- 工程（`.lvproj`）里条目的 URL 相对**工程节点**，比工程文件所在目录多一层：与工程同目录的文件写 `../x.vi`。写成 `x.vi` 会被解析到 `<...>.lvproj/x.vi`，工程照常打开（`errorCode 0`）但条目落进 `missingFiles`（`Invalid file/path`）——症状是「库引了却一个成员都不生效」。
- lvlib 的成员条目 URL 相对 **lvlib 文件自身**（同文件夹成员写 `../<文件名>`），与工程条目的基准不同，别混用。
- `lvai_describe_project` 读的是**内存里已加载**的工程：磁盘改对后同一路径仍返回旧结果；把工程复制成另一个 `.lvproj` 用新路径加载，才能看到磁盘上的新内容。
- 判断 VI 属于哪个库看 `lvai_describe_project` 返回的 `libraries[].items[]`（`missingItems: []` 即全部解析）；`lvai_vi_terminals` 对生成器刚创建或已按裸文件加载的 VI 只报文件名、不显示 `库.lvlib:` 前缀，拿它验证归属会一直「失败」。

## 主动自查

评审只覆盖改动的行。以下三招在**评审没覆盖的方向**上一轮找出过 5 处缺陷。

**一、横向扫查：全类型码 × 恶意输入。** 对每个类型码构造合法类型对象，喂一组不合适的值（`None`、字符串、浮点、负数、极大值、空序列、`object()`、`True`），穿过所有公开入口，只捕获 `ArgumentFormatError`，其余任何异常都算缺陷。更有价值的是抓**静默错误**：多余的位置值被丢掉、浮点被截断、编号取低位——这些不抛异常，只能靠「输入与输出是否相符」来抓。反方向也要扫：随机文本进解码入口，看是否有非预期异常、警告或病态耗时。

**二、模糊测试解析侧。** 用真实样本派生用例：逐长度截断、逐字节翻转（多掩码）、随机字节、带合法头部的随机字节、极大的计数字段。判定不是「没崩」，而是三条同时成立：

- 只出现预期的拒绝异常
- 没有 `MemoryError` / `RecursionError`
- 单次耗时正常（没有因声明的巨大计数而长时间循环或大块分配）

**三、对称性检查。** 把任一侧能产出的数据交给另一侧，看是否被拒。这条找出过「外部传入的字节编得出但读不回来」和「编码器没有解码器拥有的嵌套上限」。

发现一律固化为回归：扫查用参数化、模糊测试用固定随机种子、实测样本用真实字节字面量。一次性脚本没有价值。

"""CSM MassData 引用参数（MassData）的实现（私有包）。

打包方式入口是 `csm.arguments.MassData`，它转出本包的模块与函数。

按职责分模块：

    reference  参数字符串的解析、格式化与 DataType 字段提取
    store      进程内环形缓冲区（无对应随包二进制或共享核心加载失败时使用）
    native     随包共享核心二进制（csm_massdata）的 ctypes 适配
    backend    选择共享核心或进程内实现（环境变量 CSM_MASSDATA_BACKEND）
    bin/       随包分发的各平台/位数二进制
"""

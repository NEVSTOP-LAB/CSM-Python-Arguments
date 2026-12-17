"""MassData 引用参数（`<MassData>Start:<N>;Size:<N>[;DataType:<T>]`）编解码测试。"""

import os
import random
import struct
import threading

import pytest

from csm.arguments import MassData, protocol
from csm.arguments._massdata import backend as massdata_backend
from csm.arguments._massdata import native as massdata_native
from csm.arguments.errors import ArgumentFormatError


@pytest.fixture(autouse=True)
def small_cache():
    """每个用例从小容量、写游标归零的状态开始。"""
    MassData.config_massdata_parameter_cache_size(4096, reset=True)
    yield


@pytest.fixture(scope="module", autouse=True)
def restore_default_cache():
    """本模块结束后恢复默认缓存容量，避免影响同进程中的其他测试。"""
    yield
    MassData.config_massdata_parameter_cache_size(MassData.DEFAULT_CACHE_SIZE, reset=True)


def test_marker_and_argument_type():
    """类型标记为 MassData，`argument_type` 能提取该标记。"""
    argument = MassData.convert_massdata_to_argument(b"abc")
    assert protocol.MASSDATA == "MassData"
    assert argument.startswith("<MassData>Start:")
    assert protocol.argument_type(argument) == "MassData"


def test_round_trip_without_datatype():
    """不带 DataType 的引用可往返任意字节，且不附 DataType 字段。"""
    payloads = [
        b"",
        b"abc",
        bytes(range(256)),
        struct.pack("<8i", 10, 20, 30, 40, 50, 60, 70, 80),
        b"\x00\xff\x10\n\r;<>%",
    ]
    for payload in payloads:
        argument = MassData.convert_massdata_to_argument(payload)
        assert argument.startswith("<MassData>Start:")
        assert ";DataType:" not in argument
        assert MassData.convert_argument_to_massdata(argument) == payload
        assert MassData.massdata_data_type_string(argument) == ""


def test_round_trip_with_datatype():
    """带 DataType 的引用保留类型标签并可往返原始字节。"""
    payload = struct.pack("<4d", 1.5, -2.5, 3.5, -4.5)
    argument = MassData.convert_massdata_to_argument_with_datatype(payload, "1D DBL")
    assert argument.startswith("<MassData>Start:")
    assert argument.endswith(";DataType:1D DBL")
    assert MassData.massdata_data_type_string(argument) == "1D DBL"
    assert MassData.convert_argument_to_massdata(argument) == payload


def test_round_trip_with_special_datatypes():
    """共享核心不校验 DataType 内容，仅受参数总长度约束。"""
    for data_type in ("", ";", "<", ">", "1D I32;extra", "中文类型"):
        argument = MassData.convert_massdata_to_argument_with_datatype(b"x", data_type)
        assert argument.endswith(";DataType:" + data_type)
        assert MassData.convert_argument_to_massdata(argument) == b"x"

    long_type = "x" * MassData.MAX_DATATYPE_LEN
    argument = MassData.convert_massdata_to_argument_with_datatype(b"x", long_type)
    assert argument.endswith(";DataType:" + long_type)


def test_accepts_bytes_like_data():
    """bytes、bytearray、memoryview 与 None 均可作为数据输入。"""
    payload = b"hello world"
    for data in (payload, bytearray(payload), memoryview(payload)):
        argument = MassData.convert_massdata_to_argument(data)
        assert MassData.convert_argument_to_massdata(argument) == payload

    reversed_view = memoryview(b"abcdef")[::-1]
    argument = MassData.convert_massdata_to_argument(reversed_view)
    assert MassData.convert_argument_to_massdata(argument) == b"fedcba"

    empty_argument = MassData.convert_massdata_to_argument(None)
    assert empty_argument.endswith(";Size:0")
    assert MassData.convert_argument_to_massdata(empty_argument) == b""


def test_encode_rejects_invalid_data():
    """非字节类数据一律以 ArgumentFormatError 拒绝。"""
    for data in ("abc", 1, 1.5, object(), [1, 2], {"a": 1}):
        with pytest.raises(ArgumentFormatError):
            MassData.convert_massdata_to_argument(data)

    released = memoryview(b"abc")
    released.release()
    with pytest.raises(ArgumentFormatError):
        MassData.convert_massdata_to_argument(released)


def test_encode_rejects_invalid_datatype():
    """DataType 必须是不含 NUL 的可编码字符串。"""
    for data_type in (None, 1, b"I32", ["I32"], "\x00", "a\x00b", "\ud800"):
        with pytest.raises(ArgumentFormatError):
            MassData.convert_massdata_to_argument_with_datatype(b"x", data_type)


def test_datatype_string_rules():
    """DataType 提取查找第一个字段、到下一个分号为止，缺失或非完整参数也返回空串。"""
    cases = [
        ("<MassData>Start:0;Size:0", ""),
        ("<MassData>Start:0;Size:0;DataType:1D I32", "1D I32"),
        ("<MassData>Start:0;Size:0;DataType:", ""),
        ("garbage", ""),
        ("prefix DataType:I32;other", "I32"),
        ("DataType:A;DataType:B", "A"),
        ("datatype:I32", ""),
        (";DataType:abc;", "abc"),
        ("<MassData>Start:0;Size:0;DataType:" + "x" * 128, "x" * 128),
        ("", ""),
        (None, ""),
    ]
    for argument, expected in cases:
        assert MassData.massdata_data_type_string(argument) == expected


def test_parse_rules_valid():
    """合法引用支持前导零、空串与忽略 Size 之后的附加内容。"""
    argument = MassData.convert_massdata_to_argument(b"A")
    assert MassData.convert_argument_to_massdata(argument) == b"A"
    assert MassData.convert_argument_to_massdata("") == b""
    assert MassData.convert_argument_to_massdata(None) == b""

    start, size = 0, 1
    variants = [
        "<MassData>Start:%d;Size:%d" % (start, size),
        "<MassData>Start:000000;Size:00001",
        "<MassData>Start:0;Size:1;other",
        "<MassData>Start:0;Size:1;DataType:1D I32",
        "<MassData>Start:0;Size:1 ",
    ]
    for text in variants:
        assert MassData.convert_argument_to_massdata(text) == b"A"

    assert MassData.convert_argument_to_massdata("<MassData>Start:63;Size:0") == b""


def test_parse_rejects_invalid_arguments():
    """缺少前缀、字段不合法或溢出 u64 的引用一律拒绝。"""
    bad = [
        "garbage",
        " <MassData>Start:0;Size:0",
        "<massdata>Start:0;Size:0",
        "<MassData>",
        "<MassData>Start:",
        "<MassData>Start:;Size:0",
        "<MassData>Start:-1;Size:0",
        "<MassData>Start:+1;Size:0",
        "<MassData>Start:0x10;Size:0",
        "<MassData>Start: 1;Size:0",
        "<MassData>Start:1Size:0",
        "<MassData>Start:1;Size:",
        "<MassData>Start:1;Size:-1",
        "<MassData>Start:1;Size:+1",
        "<MassData>Start:1;Size: 1",
        "<HEXSTR>2600",
        "<MassData>Start:18446744073709551616;Size:0",
        "<MassData>Start:0;Size:18446744073709551616",
    ]
    for text in bad:
        with pytest.raises(ArgumentFormatError):
            MassData.convert_argument_to_massdata(text)


def test_parse_long_digit_run_rejected_fast():
    """超长数字串快速拒绝，不构造任意精度大整数。"""
    bad = "<MassData>Start:" + ("9" * 1000000) + ";Size:0"
    with pytest.raises(ArgumentFormatError):
        MassData.convert_argument_to_massdata(bad)


def test_range_checks_against_cache_capacity():
    """Start 必须小于容量、Size 不得超过容量。"""
    MassData.config_massdata_parameter_cache_size(16, reset=True)
    for start in (16, 17, 999):
        with pytest.raises(ArgumentFormatError):
            MassData.convert_argument_to_massdata("<MassData>Start:%d;Size:0" % start)
    for size in (17, 100):
        with pytest.raises(ArgumentFormatError):
            MassData.convert_argument_to_massdata("<MassData>Start:0;Size:%d" % size)
    assert MassData.convert_argument_to_massdata("<MassData>Start:15;Size:0") == b""
    assert MassData.convert_argument_to_massdata("<MassData>Start:10;Size:6") == bytes(6)


def test_ring_write_and_read_wrap():
    """环形缓冲区读写跨末尾回绕。"""
    MassData.config_massdata_parameter_cache_size(8, reset=True)
    first = MassData.convert_massdata_to_argument(b"abcde")
    assert first == "<MassData>Start:0;Size:5"
    second = MassData.convert_massdata_to_argument(b"VWXYZ")
    assert second == "<MassData>Start:5;Size:5"
    assert MassData.convert_argument_to_massdata(second) == b"VWXYZ"
    assert MassData.convert_argument_to_massdata(first) == b"YZcde"


def test_overwritten_argument_reads_current_data():
    """旧引用读取当前位置的数据，不检测覆盖。"""
    MassData.config_massdata_parameter_cache_size(32, reset=True)
    first_argument = MassData.convert_massdata_to_argument(bytes(range(1, 9)))
    MassData.convert_massdata_to_argument(bytes(range(32)))
    assert MassData.convert_argument_to_massdata(first_argument) == bytes(range(24, 32))


def test_cache_too_small_and_failed_encode_does_not_advance():
    """数据超过容量时拒绝；失败的编码不推进写游标、不写入数据。"""
    MassData.config_massdata_parameter_cache_size(16, reset=True)
    with pytest.raises(ArgumentFormatError):
        MassData.convert_massdata_to_argument(bytes(17))
    assert MassData.convert_massdata_to_argument(b"abc") == "<MassData>Start:0;Size:3"

    MassData.config_massdata_parameter_cache_size(64, reset=True)
    assert MassData.convert_massdata_to_argument(b"ab") == "<MassData>Start:0;Size:2"
    with pytest.raises(ArgumentFormatError):
        MassData.convert_massdata_to_argument_with_datatype(b"cd", "x" * 300)
    assert MassData.convert_massdata_to_argument(b"cd") == "<MassData>Start:2;Size:2"


def test_config_validation():
    """容量范围为 1..1 GiB，reset 必须是布尔值。"""
    invalid_sizes = [0, -1, MassData.MAX_CACHE_SIZE + 1, True, False, 1.0, "64", None]
    for size in invalid_sizes:
        with pytest.raises(ArgumentFormatError):
            MassData.config_massdata_parameter_cache_size(size)
    for reset in (1, 0, "true", None):
        with pytest.raises(ArgumentFormatError):
            MassData.config_massdata_parameter_cache_size(64, reset)


def test_config_same_capacity_keeps_data_without_reset():
    """未重置且容量相同时不切换数据区，旧引用仍可读。"""
    MassData.config_massdata_parameter_cache_size(1024, reset=True)
    argument = MassData.convert_massdata_to_argument(b"payload")
    assert argument == "<MassData>Start:0;Size:7"
    MassData.config_massdata_parameter_cache_size(1024, reset=False)
    assert MassData.convert_argument_to_massdata(argument) == b"payload"


def test_config_reset_clears_data_and_cursor():
    """reset 重建数据区并归零写游标。"""
    MassData.config_massdata_parameter_cache_size(1024, reset=True)
    argument = MassData.convert_massdata_to_argument(b"payload")
    MassData.config_massdata_parameter_cache_size(1024, reset=True)
    assert MassData.convert_argument_to_massdata(argument) == bytes(7)
    assert MassData.convert_massdata_to_argument(b"abc") == "<MassData>Start:0;Size:3"


def test_config_change_capacity_without_reset_replaces_data():
    """容量变化且未重置时替换数据区，写游标从旧值之后继续。"""
    MassData.config_massdata_parameter_cache_size(16, reset=True)
    old_argument = MassData.convert_massdata_to_argument(b"abcd")
    assert old_argument == "<MassData>Start:0;Size:4"
    MassData.config_massdata_parameter_cache_size(32, reset=False)
    assert MassData.convert_argument_to_massdata(old_argument) == bytes(4)
    assert MassData.convert_massdata_to_argument(b"x") == "<MassData>Start:5;Size:1"


def test_parameter_status():
    """状态反映最近一次读写操作与当前容量。"""
    MassData.config_massdata_parameter_cache_size(1024, reset=True)
    active_read, active_write, cache_size = MassData.massdata_parameter_status()
    assert isinstance(active_read, MassData.MassDataOperation)
    assert isinstance(active_write, MassData.MassDataOperation)
    assert (active_read.start, active_read.size, active_read.total) == (0, 0, 1024)
    assert (active_write.start, active_write.size, active_write.total) == (0, 0, 1024)
    assert cache_size == 1024

    payload = bytes([9, 8, 7, 6, 5])
    argument = MassData.convert_massdata_to_argument(payload)
    active_read, active_write, cache_size = MassData.massdata_parameter_status()
    assert (active_write.start, active_write.size) == (0, len(payload))
    assert (active_write.total, cache_size) == (1024, 1024)

    assert MassData.convert_argument_to_massdata(argument) == payload
    active_read, active_write, cache_size = MassData.massdata_parameter_status()
    assert (active_read.start, active_read.size, active_read.total) == (0, len(payload), 1024)
    assert cache_size == 1024


def test_thread_safety():
    """多线程并发编码/解码不会损坏内部状态。"""
    MassData.config_massdata_parameter_cache_size(1024 * 1024, reset=True)
    errors = []
    barrier = threading.Barrier(8)

    def worker(tid):
        barrier.wait()
        for index in range(100):
            payload = struct.pack("<2I", tid, index) * 8
            try:
                argument = MassData.convert_massdata_to_argument(payload)
                restored = MassData.convert_argument_to_massdata(argument)
            except Exception as exc:  # pragma: no cover - 失败时收集线程内异常
                errors.append("%s: %s" % (type(exc).__name__, exc))
                return
            if restored != payload:
                errors.append("tid=%d index=%d 数据不一致" % (tid, index))
                return

    threads = [threading.Thread(target=worker, args=(tid,)) for tid in range(8)]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join()
    assert errors == []


def test_random_arguments_only_raise_argument_format_error():
    """随机构造的文本只允许正常解码或抛 ArgumentFormatError。"""
    random.seed(20261216)
    alphabet = "<MassData>Start:Size:DataType:0123456789;abc xyz"
    for _ in range(300):
        text = "".join(random.choice(alphabet) for _ in range(random.randint(0, 48)))
        try:
            MassData.convert_argument_to_massdata(text)
        except ArgumentFormatError:
            pass


def test_top_level_exports():
    """包根导出 MassData 模块与编码函数。"""
    import csm.arguments as arguments

    assert arguments.MassData is MassData
    assert arguments.convert_massdata_to_argument is MassData.convert_massdata_to_argument
    assert arguments.convert_argument_to_massdata is MassData.convert_argument_to_massdata
    assert arguments.massdata_data_type_string is MassData.massdata_data_type_string
    assert "MassData" in arguments.__all__


@pytest.mark.parametrize(
    "system,machine,bits,expected",
    [
        ("win32", "AMD64", 32, ("win32", "csm_massdata.x86.dll")),
        ("win32", "x86", 32, ("win32", "csm_massdata.x86.dll")),
        ("win32", "AMD64", 64, ("win64", "csm_massdata.x64.dll")),
        ("win32", "ARM64", 64, None),
        ("linux", "x86_64", 64, ("linux64", "libcsm_massdata.x64.so")),
        ("linux", "amd64", 64, ("linux64", "libcsm_massdata.x64.so")),
        ("linux", "aarch64", 64, ("linux-arm64", "libcsm_massdata.arm64.so")),
        ("linux", "arm64", 64, ("linux-arm64", "libcsm_massdata.arm64.so")),
        ("linux", "riscv64", 64, None),
        ("darwin", "x86_64", 64, None),
    ],
)
def test_selects_bundled_binary(system, machine, bits, expected):
    """按操作系统、CPU 架构与 Python 位数选择不同的随包二进制。"""
    assert massdata_native._select_binary(system, machine, bits) == expected


@pytest.mark.parametrize(
    "relative,magic",
    [
        (("win32", "csm_massdata.x86.dll"), b"MZ"),
        (("win64", "csm_massdata.x64.dll"), b"MZ"),
        (("linux64", "libcsm_massdata.x64.so"), b"\x7fELF"),
        (("linux-arm64", "libcsm_massdata.arm64.so"), b"\x7fELF"),
    ],
)
def test_bundled_binaries_are_present(relative, magic):
    """四个平台的随包二进制都已进入包目录且格式正确。"""
    path = os.path.join(massdata_native._BIN_DIR, *relative)
    assert os.path.isfile(path)
    with open(path, "rb") as handle:
        assert handle.read(len(magic)) == magic


def test_loads_bundled_library_on_supported_platform():
    """当前受支持平台加载包内二进制，不依赖环境变量。"""
    if massdata_native.library_path() is None:
        pytest.skip("当前平台没有随包二进制")
    assert os.path.isfile(massdata_native.library_path())
    assert isinstance(massdata_native.load_store(), massdata_native.NativeStore)
    assert isinstance(massdata_backend.get_store(), massdata_native.NativeStore)


def test_environment_override_is_ignored(monkeypatch):
    """不再查找外部库；设置旧的环境变量也不影响随包二进制的加载。"""
    monkeypatch.setenv("CSM_MASSDATA_LIBRARY", "/nonexistent/csm_massdata")
    if massdata_native.library_path() is None:
        pytest.skip("当前平台没有随包二进制")
    assert isinstance(massdata_native.load_store(), massdata_native.NativeStore)

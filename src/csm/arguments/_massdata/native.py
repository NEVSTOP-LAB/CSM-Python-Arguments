"""共享 MassData 核心动态库（csm_massdata）的 ctypes 适配。

按当前平台与 Python 进程位数加载随包分发的 `bin/` 下二进制：

- Windows 32 位：`win32/csm_massdata.x86.dll`
- Windows 64 位：`win64/csm_massdata.x64.dll`
- Linux x86_64：`linux64/libcsm_massdata.x64.so`
- Linux arm64 / aarch64：`linux-arm64/libcsm_massdata.arm64.so`
"""

import ctypes
import os
import platform
import struct
import sys

from ..errors import ArgumentFormatError
from . import reference

#: 共享核心 ABI 版本
ABI_VERSION = 2

#: 随包二进制所在目录
_BIN_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "bin")

#: 核心返回状态码的名称
_STATUS_NAMES = {
    0: "OK",
    -1: "ERR_INVALID_ARG",
    -2: "ERR_BUFFER_TOO_SMALL",
    -3: "ERR_PARSE",
    -4: "ERR_OVERWRITTEN",
    -5: "ERR_CACHE_TOO_SMALL",
    -6: "ERR_NO_MEMORY",
    -7: "ERR_IO",
    -8: "ERR_ABI_MISMATCH",
    -9: "ERR_ARENA_NAME",
}


class _NativeOperation(ctypes.Structure):
    _fields_ = [("start", ctypes.c_int32), ("size", ctypes.c_int32), ("total", ctypes.c_int32)]


def _status_error(status):
    name = _STATUS_NAMES.get(status, "UNKNOWN")
    return ArgumentFormatError("MassData 共享核心返回 %s(%d)" % (name, status))


def _select_binary(system, machine, bits):
    """按操作系统、CPU 架构与进程位数选择包内二进制相对路径。"""
    system = system.lower()
    machine = machine.lower()
    if system.startswith("win"):
        if "arm" in machine:
            return None
        if bits == 32:
            return ("win32", "csm_massdata.x86.dll")
        if bits == 64:
            return ("win64", "csm_massdata.x64.dll")
        return None
    if system.startswith("linux"):
        if machine in ("x86_64", "amd64"):
            return ("linux64", "libcsm_massdata.x64.so")
        if machine in ("aarch64", "arm64"):
            return ("linux-arm64", "libcsm_massdata.arm64.so")
        return None
    return None


def library_path():
    """返回当前平台与位数对应的随包共享核心库路径；无匹配二进制时返回 None。"""
    bits = struct.calcsize("P") * 8
    selected = _select_binary(sys.platform, platform.machine(), bits)
    if selected is None:
        return None
    return os.path.join(_BIN_DIR, selected[0], selected[1])


def _bind(library):
    library.CSM_MassDataGetAbiVersion.argtypes = []
    library.CSM_MassDataGetAbiVersion.restype = ctypes.c_uint32
    if library.CSM_MassDataGetAbiVersion() != ABI_VERSION:
        raise ArgumentFormatError(
            "csm_massdata 共享核心 ABI 版本与本适配不一致（期望 %d）" % ABI_VERSION)

    library.CSM_ConfigMassDataParameterCacheSize.argtypes = [ctypes.c_int32, ctypes.c_int32]
    library.CSM_ConfigMassDataParameterCacheSize.restype = ctypes.c_int
    library.CSM_ConvertMassDataToArgument.argtypes = [
        ctypes.c_void_p, ctypes.c_size_t, ctypes.c_void_p, ctypes.c_size_t,
    ]
    library.CSM_ConvertMassDataToArgument.restype = ctypes.c_int
    library.CSM_ConvertMassDataToArgumentWithDataType.argtypes = [
        ctypes.c_void_p, ctypes.c_size_t, ctypes.c_char_p, ctypes.c_void_p, ctypes.c_size_t,
    ]
    library.CSM_ConvertMassDataToArgumentWithDataType.restype = ctypes.c_int
    library.CSM_ConvertArgumentToMassData.argtypes = [
        ctypes.c_char_p, ctypes.c_void_p, ctypes.c_size_t, ctypes.POINTER(ctypes.c_size_t),
    ]
    library.CSM_ConvertArgumentToMassData.restype = ctypes.c_int
    library.CSM_MassDataResolveArgument.argtypes = [
        ctypes.c_char_p, ctypes.POINTER(ctypes.c_size_t),
    ]
    library.CSM_MassDataResolveArgument.restype = ctypes.c_int
    library.CSM_MassDataParameterStatus.argtypes = [
        ctypes.POINTER(_NativeOperation), ctypes.POINTER(_NativeOperation),
        ctypes.POINTER(ctypes.c_int32),
    ]
    library.CSM_MassDataParameterStatus.restype = ctypes.c_int
    return library


def _open_library(path):
    try:
        library = ctypes.CDLL(path)
    except OSError as exc:
        raise ArgumentFormatError("无法加载随包的 MassData 共享核心库 %s: %s" % (path, exc))
    try:
        return _bind(library)
    except AttributeError as exc:
        raise ArgumentFormatError("MassData 共享核心库缺少所需符号: %s" % exc)


class NativeStore:
    """共享核心动态库的后端封装，公开方法与 `LocalStore` 一致。"""

    def __init__(self, library):
        self._library = library

    def config(self, size, reset):
        status = self._library.CSM_ConfigMassDataParameterCacheSize(size, 1 if reset else 0)
        if status != 0:
            raise _status_error(status)

    def encode(self, data, data_type):
        length = len(data)
        if length:
            source = (ctypes.c_char * length).from_buffer_copy(data)
            pointer = ctypes.cast(source, ctypes.c_void_p)
        else:
            source = None
            pointer = None
        argument = ctypes.create_string_buffer(reference.MAX_ARGUMENT_LEN)
        if data_type is None:
            status = self._library.CSM_ConvertMassDataToArgument(
                pointer, length, argument, len(argument))
        else:
            status = self._library.CSM_ConvertMassDataToArgumentWithDataType(
                pointer, length, data_type.encode("utf-8"), argument, len(argument))
        del source
        if status != 0:
            raise _status_error(status)
        try:
            return argument.value.decode("utf-8")
        except UnicodeDecodeError as exc:
            raise ArgumentFormatError("MassData 共享核心返回的参数不是合法 UTF-8: %s" % exc)

    def decode(self, argument):
        if argument == "":
            return b""
        try:
            encoded = argument.encode("utf-8")
        except UnicodeEncodeError as exc:
            raise ArgumentFormatError("MassData 参数无法编码为 UTF-8: %s" % exc)
        resolved = ctypes.c_size_t()
        status = self._library.CSM_MassDataResolveArgument(encoded, ctypes.byref(resolved))
        if status != 0:
            raise _status_error(status)
        required = resolved.value
        for _ in range(2):
            try:
                buffer = ctypes.create_string_buffer(required) if required else None
            except (MemoryError, OverflowError):
                raise ArgumentFormatError("MassData 分配读取缓冲区失败")
            out_size = ctypes.c_size_t()
            status = self._library.CSM_ConvertArgumentToMassData(
                encoded, buffer if buffer is not None else None, required,
                ctypes.byref(out_size))
            if status == 0:
                if out_size.value == 0:
                    return b""
                return ctypes.string_at(buffer, out_size.value)
            if status == -2 and out_size.value > required:
                required = out_size.value
                continue
            raise _status_error(status)
        raise _status_error(-2)

    def status(self):
        active_read = _NativeOperation()
        active_write = _NativeOperation()
        cache_size = ctypes.c_int32()
        status = self._library.CSM_MassDataParameterStatus(
            ctypes.byref(active_read), ctypes.byref(active_write), ctypes.byref(cache_size))
        if status != 0:
            raise _status_error(status)
        return (
            (active_read.start, active_read.size, active_read.total),
            (active_write.start, active_write.size, active_write.total),
            cache_size.value,
        )


def load_store():
    """加载随包的共享核心动态库并返回 `NativeStore`；当前平台无对应二进制时返回 None。"""
    path = library_path()
    if path is None:
        return None
    if not os.path.isfile(path):
        raise ArgumentFormatError("随包的 MassData 共享核心库缺失: %s" % path)
    return NativeStore(_open_library(path))

"""MassData 的进程内环形缓冲区实现。

当前平台没有对应的随包共享核心二进制时使用本实现。行为与共享核心一致：

- `Start` 是环形缓冲区位置（[0, 容量)），`Size` 不超过容量。
- 缓存容量变化（`reset` 为 False 且容量不同）时重建数据区，写游标在旧值上递增 1；
  `reset` 为 True 时写游标归零。
- 旧参数读取当前位置的数据，不检测覆盖。
"""

import threading

from ..errors import ArgumentFormatError
from . import reference

#: 无符号 64 位整数上界
_UINT64_MAX = reference.UINT64_MAX


class LocalStore:
    """进程内 MassData 环形缓冲区。"""

    def __init__(self):
        self._lock = threading.Lock()
        self._capacity = reference.DEFAULT_CACHE_SIZE
        self._buffer = None
        self._write_total = 0
        self._last_read = (0, 0)
        self._last_write = (0, 0)

    @staticmethod
    def _ring_write(buffer, capacity, offset, data):
        first_run = capacity - offset
        length = len(data)
        if length <= first_run:
            buffer[offset:offset + length] = data
        else:
            buffer[offset:offset + first_run] = data[:first_run]
            buffer[0:length - first_run] = data[first_run:]

    @staticmethod
    def _ring_read(buffer, capacity, offset, size):
        if size == 0:
            return b""
        if buffer is None:
            return bytes(size)
        first_run = capacity - offset
        if size <= first_run:
            return bytes(buffer[offset:offset + size])
        return bytes(buffer[offset:offset + first_run]) + bytes(buffer[0:size - first_run])

    def config(self, size, reset):
        with self._lock:
            if not reset and size == self._capacity:
                return
            if not reset and self._write_total == _UINT64_MAX:
                raise ArgumentFormatError("MassData 写游标已达 64 位无符号整数上限")
            if reset:
                next_total = 0
            else:
                next_total = self._write_total + 1
            self._capacity = size
            self._buffer = None
            self._write_total = next_total
            self._last_read = (0, 0)
            self._last_write = (0, 0)

    def encode(self, data, data_type):
        length = len(data)
        with self._lock:
            capacity = self._capacity
            if length > capacity:
                raise ArgumentFormatError(
                    "MassData 数据长度 %d 字节超过缓存容量 %d 字节" % (length, capacity))
            if length > 0 and self._write_total > _UINT64_MAX - length:
                raise ArgumentFormatError("MassData 写游标溢出 64 位无符号整数范围")
            offset = self._write_total % capacity
            argument = reference.format_argument(offset, length, data_type)
            if length > 0:
                if self._buffer is None:
                    try:
                        self._buffer = bytearray(capacity)
                    except (MemoryError, OverflowError) as exc:
                        raise ArgumentFormatError("MassData 分配缓存失败: %s" % exc)
                self._ring_write(self._buffer, capacity, offset, data)
                self._write_total += length
            self._last_write = (offset, length)
            return argument

    def decode(self, argument):
        if argument == "":
            return b""
        start, size = reference.parse_argument(argument)
        with self._lock:
            capacity = self._capacity
            if start >= capacity or size > capacity:
                raise ArgumentFormatError(
                    "MassData 引用的范围（Start:%d;Size:%d）超出当前缓存容量 %d" %
                    (start, size, capacity))
            try:
                result = self._ring_read(self._buffer, capacity, start, size)
            except (MemoryError, OverflowError) as exc:
                raise ArgumentFormatError("MassData 分配读取缓冲区失败: %s" % exc)
            self._last_read = (start, size)
            return result

    def status(self):
        with self._lock:
            capacity = self._capacity
            read_start, read_size = self._last_read
            write_start, write_size = self._last_write
            return (
                (read_start % capacity, read_size, capacity),
                (write_start % capacity, write_size, capacity),
                capacity,
            )

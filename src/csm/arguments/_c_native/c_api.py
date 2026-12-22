"""ctypes adapter for the bundled CSM-C-Arguments C API."""

import ctypes
import os
import operator
import platform
import struct
import sys
import threading

from ..errors import ArgumentFormatError


UPSTREAM_COMMIT = "36cc3c4539268a9368a45767395f3d093c44c32b"

_BIN_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "bin")
_LIBRARY = None
_DLL_DIRECTORY_HANDLE = None
_LOAD_LOCK = threading.Lock()


class _StringView(ctypes.Structure):
    _fields_ = [("data", ctypes.c_char_p), ("length", ctypes.c_size_t)]


class _OwnedString(ctypes.Structure):
    _fields_ = [("data", ctypes.c_void_p), ("length", ctypes.c_size_t)]


class _BytesView(ctypes.Structure):
    _fields_ = [("data", ctypes.c_void_p), ("length", ctypes.c_size_t)]


class _OwnedBytes(ctypes.Structure):
    _fields_ = [("data", ctypes.c_void_p), ("length", ctypes.c_size_t)]


class _OwnedStringList(ctypes.Structure):
    _fields_ = [("items", ctypes.POINTER(_OwnedString)), ("count", ctypes.c_size_t)]


class _TypeField(ctypes.Structure):
    _fields_ = [("name", _StringView), ("type", ctypes.c_void_p)]


class _VariantAttributeView(ctypes.Structure):
    _fields_ = [("name", _StringView), ("blob", _BytesView)]


class _ParsedAttribute(ctypes.Structure):
    _fields_ = [("name", _StringView), ("blob", _BytesView)]


class _ParsedVariant(ctypes.Structure):
    _fields_ = [
        ("type", ctypes.c_void_p),
        ("data", _BytesView),
        ("data_offset", ctypes.c_size_t),
        ("size", ctypes.c_size_t),
        ("attributes", ctypes.POINTER(_ParsedAttribute)),
        ("attribute_count", ctypes.c_size_t),
    ]


class _DecodedAttribute(ctypes.Structure):
    _fields_ = [
        ("name", _OwnedString),
        ("value", ctypes.c_void_p),
        ("type", ctypes.c_void_p),
    ]


class _Timestamp(ctypes.Structure):
    _fields_ = [("seconds", ctypes.c_int64), ("fraction", ctypes.c_uint64)]


class _Error(ctypes.Structure):
    _fields_ = [
        ("status", ctypes.c_int),
        ("code", ctypes.c_int32),
        ("source", _OwnedString),
    ]


class _Waveform(ctypes.Structure):
    _fields_ = [
        ("t0", _Timestamp),
        ("dt", ctypes.c_double),
        ("samples", ctypes.c_void_p),
        ("error", _Error),
        ("attributes", _OwnedBytes),
    ]


class _MassDataOperation(ctypes.Structure):
    _fields_ = [
        ("start", ctypes.c_int32),
        ("size", ctypes.c_int32),
        ("total", ctypes.c_int32),
    ]


def _platform_library_names():
    bits = struct.calcsize("P") * 8
    machine = platform.machine().lower()
    if sys.platform == "win32" and bits == 32 and "arm" not in machine:
        return "win32", "libcsm_arguments.x86.dll"
    if sys.platform == "win32" and bits == 64 and "arm" not in machine:
        return "win64", "libcsm_arguments.x64.dll"
    if sys.platform.startswith("linux") and machine in ("x86_64", "amd64"):
        return "linux64", "libcsm_arguments.x64.so"
    if sys.platform.startswith("linux") and machine in ("aarch64", "arm64"):
        return "linux-arm64", "libcsm_arguments.arm64.so"
    raise ArgumentFormatError(
        "CSM-C-Arguments 未提供当前平台的动态库：%s/%s" % (sys.platform, machine))


def _bind(library):
    def bind(name, arguments, result):
        function = getattr(library, name)
        function.argtypes = arguments
        function.restype = result

    pointer = ctypes.c_void_p
    size = ctypes.c_size_t
    int32 = ctypes.c_int32
    bind("csm_arg_last_error", [], ctypes.c_char_p)
    bind("csm_arg_str_free", [ctypes.POINTER(_OwnedString)], None)
    bind("csm_arg_bytes_free", [ctypes.POINTER(_OwnedBytes)], None)

    bind("csm_arg_make_string_arguments_safe",
         [_StringView, ctypes.c_int, ctypes.POINTER(_OwnedString)], ctypes.c_int)
    bind("csm_arg_revert_arguments_safe_string",
         [_StringView, ctypes.c_int, ctypes.POINTER(_OwnedString)], ctypes.c_int)
    bind("csm_arg_convert_error_to_argument",
         [ctypes.c_int, ctypes.c_int64, _StringView,
          ctypes.POINTER(_OwnedString)], ctypes.c_int)
    bind("csm_arg_convert_argument_to_error",
         [_StringView, ctypes.POINTER(_Error)], ctypes.c_int)
    bind("csm_arg_error_free", [ctypes.POINTER(_Error)], None)
    bind("csm_arg_argument_type",
         [_StringView, ctypes.POINTER(_OwnedString)], ctypes.c_int)

    bind("csm_arg_convert_massdata_to_argument",
         [pointer, size, ctypes.POINTER(_OwnedString)], ctypes.c_int)
    bind("csm_arg_convert_massdata_to_argument_with_datatype",
         [pointer, size, _StringView, ctypes.POINTER(_OwnedString)], ctypes.c_int)
    bind("csm_arg_convert_argument_to_massdata",
         [_StringView, ctypes.POINTER(_OwnedBytes)], ctypes.c_int)
    bind("csm_arg_massdata_data_type_string",
         [_StringView, ctypes.POINTER(_OwnedString)], ctypes.c_int)
    bind("csm_arg_config_massdata_parameter_cache_size",
         [size, ctypes.c_int], ctypes.c_int)
    bind("csm_arg_massdata_parameter_status",
         [ctypes.POINTER(_MassDataOperation), ctypes.POINTER(_MassDataOperation),
          ctypes.POINTER(size)], ctypes.c_int)

    bind("csm_arg_type_null", [], pointer)
    bind("csm_arg_type_numeric", [ctypes.c_uint8], pointer)
    bind("csm_arg_type_boolean", [], pointer)
    bind("csm_arg_type_string", [], pointer)
    bind("csm_arg_type_path", [], pointer)
    bind("csm_arg_type_picture", [], pointer)
    bind("csm_arg_type_refnum", [], pointer)
    bind("csm_arg_type_variant", [], pointer)
    bind("csm_arg_type_timestamp", [], pointer)
    bind("csm_arg_type_error_cluster", [], pointer)
    bind("csm_arg_type_array", [pointer, ctypes.c_uint16], pointer)
    bind("csm_arg_type_cluster", [ctypes.POINTER(_TypeField), size], pointer)
    bind("csm_arg_type_enum", [ctypes.c_uint8, ctypes.POINTER(_StringView), size], pointer)
    bind("csm_arg_type_waveform", [pointer], pointer)
    bind("csm_arg_type_named", [pointer, _StringView], pointer)
    bind("csm_arg_type_release", [pointer], None)
    bind("csm_arg_type_code", [pointer], ctypes.c_uint8)
    bind("csm_arg_type_subtype", [pointer], ctypes.c_uint16)
    bind("csm_arg_type_name", [pointer], _StringView)
    bind("csm_arg_type_element", [pointer], pointer)
    bind("csm_arg_type_ndims", [pointer], ctypes.c_uint16)
    bind("csm_arg_type_field_count", [pointer], size)
    bind("csm_arg_type_field_name", [pointer, size], _StringView)
    bind("csm_arg_type_field_type", [pointer, size], pointer)
    bind("csm_arg_type_enum_item_count", [pointer], size)
    bind("csm_arg_type_enum_item", [pointer, size], _StringView)
    bind("csm_arg_type_infer", [pointer, ctypes.POINTER(pointer)], ctypes.c_int)
    bind("csm_arg_checked_array_shape",
         [pointer, ctypes.c_uint16, ctypes.POINTER(ctypes.c_int64)], ctypes.c_int)

    bind("csm_arg_value_null", [], pointer)
    bind("csm_arg_value_bool", [ctypes.c_int], pointer)
    bind("csm_arg_value_int", [ctypes.c_int64], pointer)
    bind("csm_arg_value_uint", [ctypes.c_uint64], pointer)
    bind("csm_arg_value_float", [ctypes.c_double], pointer)
    bind("csm_arg_value_complex", [ctypes.c_double, ctypes.c_double], pointer)
    bind("csm_arg_value_string", [pointer, size], pointer)
    bind("csm_arg_value_bytes", [pointer, size], pointer)
    bind("csm_arg_value_array", [], pointer)
    bind("csm_arg_value_cluster", [], pointer)
    bind("csm_arg_value_timestamp", [ctypes.c_int64, ctypes.c_uint64], pointer)
    bind("csm_arg_value_error", [ctypes.c_int, int32, _StringView], pointer)
    bind("csm_arg_value_waveform",
         [ctypes.POINTER(_Timestamp), ctypes.c_double, pointer, ctypes.c_int, int32,
          _StringView, pointer, size], pointer)
    bind("csm_arg_value_array_append", [pointer, pointer], ctypes.c_int)
    bind("csm_arg_value_cluster_append", [pointer, _StringView, pointer], ctypes.c_int)
    bind("csm_arg_value_release", [pointer], None)
    bind("csm_arg_value_kind", [pointer], ctypes.c_int)
    bind("csm_arg_value_bool_get", [pointer], ctypes.c_int)
    bind("csm_arg_value_is_unsigned", [pointer], ctypes.c_int)
    bind("csm_arg_value_int64", [pointer], ctypes.c_int64)
    bind("csm_arg_value_uint64", [pointer], ctypes.c_uint64)
    bind("csm_arg_value_double", [pointer], ctypes.c_double)
    bind("csm_arg_value_complex_parts", [pointer, ctypes.POINTER(ctypes.c_double),
                                          ctypes.POINTER(ctypes.c_double)], None)
    bind("csm_arg_value_string_get", [pointer], _StringView)
    bind("csm_arg_value_bytes_get", [pointer], _BytesView)
    bind("csm_arg_value_array_count", [pointer], size)
    bind("csm_arg_value_array_at", [pointer, size], pointer)
    bind("csm_arg_value_cluster_count", [pointer], size)
    bind("csm_arg_value_cluster_field_name", [pointer, size], _StringView)
    bind("csm_arg_value_cluster_at", [pointer, size], pointer)
    bind("csm_arg_value_timestamp_get", [pointer], ctypes.POINTER(_Timestamp))
    bind("csm_arg_value_waveform_get", [pointer], ctypes.POINTER(_Waveform))

    bind("csm_arg_build_blob",
         [pointer, pointer, ctypes.POINTER(_VariantAttributeView), size,
          ctypes.POINTER(_OwnedBytes)], ctypes.c_int)
    bind("csm_arg_decode_blob",
         [pointer, size, size, ctypes.POINTER(pointer), ctypes.POINTER(pointer),
          ctypes.POINTER(ctypes.POINTER(_DecodedAttribute)), ctypes.POINTER(size)],
         ctypes.c_int)
    bind("csm_arg_parse_blob", [pointer, size, size, ctypes.POINTER(_ParsedVariant)],
         ctypes.c_int)
    bind("csm_arg_parsed_variant_free", [ctypes.POINTER(_ParsedVariant)], None)
    bind("csm_arg_split_blob", [pointer, size, size, ctypes.POINTER(pointer),
                                ctypes.POINTER(_BytesView)], ctypes.c_int)
    bind("csm_arg_decoded_attributes_free",
         [ctypes.POINTER(_DecodedAttribute), size], None)
    bind("csm_arg_blob_size", [pointer, size, size, ctypes.POINTER(size)], ctypes.c_int)
    bind("csm_arg_encode_data", [pointer, pointer, ctypes.POINTER(_OwnedBytes)], ctypes.c_int)
    bind("csm_arg_decode_data", [pointer, pointer, size, size,
                                 ctypes.POINTER(pointer), ctypes.POINTER(size)],
         ctypes.c_int)
    bind("csm_arg_build_td", [pointer, ctypes.POINTER(_OwnedBytes)], ctypes.c_int)
    bind("csm_arg_parse_td", [pointer, size, size, ctypes.POINTER(pointer),
                              ctypes.POINTER(size)], ctypes.c_int)
    bind("csm_arg_build_record_table", [pointer, ctypes.POINTER(_OwnedBytes),
                                         ctypes.POINTER(size), ctypes.POINTER(size)], ctypes.c_int)
    bind("csm_arg_parse_record_table", [pointer, size, size, ctypes.c_uint32,
                                         ctypes.POINTER(pointer), ctypes.POINTER(size)], ctypes.c_int)
    bind("csm_arg_build_record", [pointer, ctypes.POINTER(ctypes.c_uint16), size,
                                   ctypes.POINTER(_OwnedBytes)], ctypes.c_int)
    bind("csm_arg_path_components", [_StringView, ctypes.POINTER(_OwnedStringList)],
         ctypes.c_int)
    bind("csm_arg_components_to_path",
         [ctypes.POINTER(_StringView), size, ctypes.POINTER(_OwnedString)], ctypes.c_int)
    bind("csm_arg_str_list_free", [ctypes.POINTER(_OwnedStringList)], None)

    bind("csm_arg_convert_data_to_hexstr",
         [pointer, pointer, ctypes.POINTER(_VariantAttributeView), size,
          ctypes.POINTER(_OwnedString)], ctypes.c_int)
    bind("csm_arg_convert_hexstr_to_data",
         [_StringView, ctypes.c_int, pointer], ctypes.c_int)
    bind("csm_arg_hexstr_result_free", [pointer], None)
    bind("csm_arg_convert_data_to_api_string_arguments",
         [pointer, pointer, ctypes.POINTER(_OwnedString)], ctypes.c_int)
    bind("csm_arg_convert_timestamp_to_api_string_arguments",
         [pointer, _StringView, ctypes.POINTER(_OwnedString)], ctypes.c_int)
    bind("csm_arg_convert_float_to_api_string_arguments",
         [pointer, ctypes.c_int, ctypes.POINTER(_OwnedString)], ctypes.c_int)
    bind("csm_arg_convert_api_string_arguments_to_data",
         [_StringView, pointer, pointer, ctypes.POINTER(pointer)], ctypes.c_int)
    return library


def _library():
    global _DLL_DIRECTORY_HANDLE, _LIBRARY
    if _LIBRARY is not None:
        return _LIBRARY
    with _LOAD_LOCK:
        if _LIBRARY is not None:
            return _LIBRARY
        folder, library_name = _platform_library_names()
        directory = os.path.join(_BIN_DIR, folder)
        library_path = os.path.join(directory, library_name)
        if not os.path.isfile(library_path):
            raise ArgumentFormatError(
                "CSM-C-Arguments 动态库文件缺失：%s" % library_path)
        dll_directory_handle = None
        try:
            if sys.platform == "win32":
                dll_directory_handle = os.add_dll_directory(directory)
            library = _bind(ctypes.CDLL(library_path))
        except (OSError, AttributeError) as error:
            raise ArgumentFormatError(
                "无法加载 CSM-C-Arguments 动态库 %s: %s" % (library_path, error))
        _DLL_DIRECTORY_HANDLE = dll_directory_handle
        _LIBRARY = library
        return _LIBRARY


def _raise_status(status):
    if status == 0:
        return
    detail = _library().csm_arg_last_error()
    if detail:
        detail = detail.decode("utf-8", "replace")
    else:
        detail = "C 状态码 %d" % status
    raise ArgumentFormatError(detail)


def _text_view(text):
    raw = text.encode("utf-8")
    return _StringView(raw, len(raw)), raw


def _bytes_view(raw):
    if raw:
        buffer = ctypes.create_string_buffer(raw)
        return _BytesView(ctypes.cast(buffer, ctypes.c_void_p), len(raw)), buffer
    return _BytesView(None, 0), None


def _read_owned_string(value):
    try:
        return ctypes.string_at(value.data, value.length).decode("utf-8")
    except UnicodeDecodeError as error:
        raise ArgumentFormatError("C 库返回了无效 UTF-8 字符串: %s" % error)


def _read_view(value):
    raw = ctypes.string_at(value.data, value.length) if value.length else b""
    return raw.decode("utf-8", "surrogateescape")


def _read_bytes(value):
    return ctypes.string_at(value.data, value.length) if value.length else b""


def _output_string(function_name, arguments):
    library = _library()
    result = _OwnedString()
    _raise_status(getattr(library, function_name)(*arguments, ctypes.byref(result)))
    try:
        return _read_owned_string(result)
    finally:
        library.csm_arg_str_free(ctypes.byref(result))


def make_string_arguments_safe(argument_string, ignore_argument_type=False):
    view, _raw = _text_view(argument_string)
    return _output_string("csm_arg_make_string_arguments_safe",
                          (view, int(ignore_argument_type)))


def revert_arguments_safe_string(safe_argument_string, force_convert=False):
    view, _raw = _text_view(safe_argument_string)
    return _output_string("csm_arg_revert_arguments_safe_string",
                          (view, int(force_convert)))


def convert_error_to_argument(error):
    view, _raw = _text_view(error.source)
    return _output_string("csm_arg_convert_error_to_argument",
                          (int(error.status), int(error.code), view))


def convert_argument_to_error(argument):
    library = _library()
    view, _raw = _text_view(argument)
    result = _Error()
    _raise_status(library.csm_arg_convert_argument_to_error(view, ctypes.byref(result)))
    try:
        from ..datatypes import LVError
        return LVError(bool(result.status), int(result.code), _read_owned_string(result.source))
    finally:
        library.csm_arg_error_free(ctypes.byref(result))


def argument_type(arguments):
    view, _raw = _text_view(arguments)
    return _output_string("csm_arg_argument_type", (view,))


def convert_massdata_to_argument(data, data_type=None):
    library = _library()
    payload, buffer = _bytes_view(data)
    if data_type is None:
        return _output_string("csm_arg_convert_massdata_to_argument",
                              (payload.data, payload.length))
    view, _raw = _text_view(data_type)
    return _output_string("csm_arg_convert_massdata_to_argument_with_datatype",
                          (payload.data, payload.length, view))


def convert_argument_to_massdata(argument):
    library = _library()
    view, _raw = _text_view(argument)
    result = _OwnedBytes()
    _raise_status(library.csm_arg_convert_argument_to_massdata(view, ctypes.byref(result)))
    try:
        return _read_bytes(result)
    finally:
        library.csm_arg_bytes_free(ctypes.byref(result))


def massdata_data_type_string(argument):
    view, _raw = _text_view(argument)
    return _output_string("csm_arg_massdata_data_type_string", (view,))


def config_massdata_parameter_cache_size(size, reset=False):
    library = _library()
    _raise_status(library.csm_arg_config_massdata_parameter_cache_size(
        int(size), int(bool(reset))))


def massdata_parameter_status():
    library = _library()
    active_read = _MassDataOperation()
    active_write = _MassDataOperation()
    cache_size = ctypes.c_size_t()
    _raise_status(library.csm_arg_massdata_parameter_status(
        ctypes.byref(active_read), ctypes.byref(active_write), ctypes.byref(cache_size)))
    return (
        (active_read.start, active_read.size, active_read.total),
        (active_write.start, active_write.size, active_write.total),
        cache_size.value,
    )


def _new_type(lvtype):
    from ..lv_variant import lvtype as types

    library = _library()
    code = lvtype.type_code
    if code == types.TYPE_NULL:
        result = library.csm_arg_type_null()
    elif code == types.TYPE_BOOLEAN:
        result = library.csm_arg_type_boolean()
    elif code == types.TYPE_STRING:
        result = library.csm_arg_type_string()
    elif code == types.TYPE_PATH:
        result = library.csm_arg_type_path()
    elif code == types.TYPE_PICTURE:
        result = library.csm_arg_type_picture()
    elif code == types.TYPE_REFNUM:
        result = library.csm_arg_type_refnum()
    elif code == types.TYPE_VARIANT:
        result = library.csm_arg_type_variant()
    elif code == types.TYPE_WAVEFORM and lvtype.sub_type == types.SUBTYPE_TIMESTAMP:
        result = library.csm_arg_type_timestamp()
    elif code == types.TYPE_WAVEFORM:
        element = _new_type(lvtype.element)
        try:
            result = library.csm_arg_type_waveform(element)
        finally:
            library.csm_arg_type_release(element)
    elif code == types.TYPE_ARRAY:
        element = _new_type(lvtype.element)
        try:
            result = library.csm_arg_type_array(element, lvtype.ndims)
        finally:
            library.csm_arg_type_release(element)
    elif code == types.TYPE_CLUSTER:
        fields = []
        keepalive = []
        for field_name, field_type in lvtype.fields:
            name, raw = _text_view(field_name)
            keepalive.append(raw)
            field_pointer = _new_type(field_type)
            fields.append(_TypeField(name, field_pointer))
            keepalive.append(field_pointer)
        field_array = (_TypeField * len(fields))(*fields) if fields else None
        try:
            result = library.csm_arg_type_cluster(field_array, len(fields))
        finally:
            for field in fields:
                library.csm_arg_type_release(field.type)
    elif code in types.ENUM_TYPE_CODES:
        names = []
        keepalive = []
        for item in getattr(lvtype, "items", ()):
            view, raw = _text_view(item)
            names.append(view)
            keepalive.append(raw)
        items = (_StringView * len(names))(*names) if names else None
        result = library.csm_arg_type_enum(code, items, len(names))
    else:
        result = library.csm_arg_type_numeric(code)
    if not result:
        _raise_status(-1)
    if lvtype.name is not None:
        name, raw = _text_view(lvtype.name)
        named = library.csm_arg_type_named(result, name)
        library.csm_arg_type_release(result)
        if not named:
            _raise_status(-1)
        result = named
    return result


def _new_value(data, lvtype):
    from .. import datatypes
    from ..lv_variant import lvtype as types

    library = _library()
    code = lvtype.type_code
    if code == types.TYPE_NULL:
        result = library.csm_arg_value_null()
    elif code == types.TYPE_BOOLEAN:
        result = library.csm_arg_value_bool(int(bool(data)))
    elif code == types.TYPE_REFNUM and isinstance(data, str):
        raw = data.encode("utf-8")
        buffer = ctypes.create_string_buffer(raw)
        result = library.csm_arg_value_string(ctypes.cast(buffer, ctypes.c_void_p), len(raw))
    elif code in types.ENUM_TYPE_CODES or code in (
            types.TYPE_I8, types.TYPE_I16, types.TYPE_I32, types.TYPE_I64,
            types.TYPE_U8, types.TYPE_U16, types.TYPE_U32, types.TYPE_U64,
            types.TYPE_REFNUM):
        if isinstance(data, bool):
            raise ArgumentFormatError("整数类型不接受布尔值")
        try:
            value = operator.index(data)
        except TypeError:
            raise ArgumentFormatError("整数类型需要整数，得到 %s" % type(data).__name__)
        unsigned = code in types.ENUM_TYPE_CODES or code in (
            types.TYPE_U8, types.TYPE_U16, types.TYPE_U32, types.TYPE_U64)
        if unsigned and not 0 <= value < (1 << 64):
            raise ArgumentFormatError("无符号整数超出 uint64 范围")
        if not unsigned and not -(1 << 63) <= value < (1 << 63):
            raise ArgumentFormatError("有符号整数超出 int64 范围")
        if unsigned and value >= 0:
            result = library.csm_arg_value_uint(value)
        else:
            result = library.csm_arg_value_int(value)
    elif code in (types.TYPE_SGL, types.TYPE_DBL):
        if isinstance(data, bool) or not isinstance(data, (int, float)):
            raise ArgumentFormatError("浮点类型需要实数，得到 %s" % type(data).__name__)
        try:
            value = float(data)
        except (OverflowError, ValueError) as error:
            raise ArgumentFormatError("无法转换为浮点数: %s" % error)
        result = library.csm_arg_value_float(value)
    elif code in (types.TYPE_CSG, types.TYPE_CDB):
        if isinstance(data, bool) or not isinstance(data, (int, float, complex)):
            raise ArgumentFormatError("复数类型需要数值，得到 %s" % type(data).__name__)
        number = complex(data)
        result = library.csm_arg_value_complex(number.real, number.imag)
    elif code in (types.TYPE_STRING, types.TYPE_PATH, types.TYPE_PICTURE):
        raw = str(data).encode("utf-8")
        buffer = ctypes.create_string_buffer(raw)
        result = library.csm_arg_value_string(ctypes.cast(buffer, ctypes.c_void_p), len(raw))
    elif code == types.TYPE_VARIANT:
        raw = types.variant_blob_bytes(data)
        view, keepalive = _bytes_view(raw)
        result = library.csm_arg_value_bytes(view.data, view.length)
    elif code == types.TYPE_ARRAY:
        _check_array_shape(data, lvtype.ndims)
        result = library.csm_arg_value_array()
        if not result:
            _raise_status(-1)
        if lvtype.ndims > 1:
            child_type = types.LVArray(lvtype.element, lvtype.ndims - 1)
        else:
            child_type = lvtype.element
        if data is None:
            values = []
        elif lvtype.ndims == 1 and not isinstance(data, (list, tuple)):
            values = [data]
        else:
            values = data
        completed = False
        try:
            for item in values:
                child = _new_value(item, child_type)
                try:
                    _raise_status(library.csm_arg_value_array_append(result, child))
                finally:
                    library.csm_arg_value_release(child)
            completed = True
        finally:
            if not completed:
                library.csm_arg_value_release(result)
    elif code == types.TYPE_CLUSTER:
        result = library.csm_arg_value_cluster()
        if not result:
            _raise_status(-1)
        completed = False
        try:
            values = types.cluster_values(lvtype, data)
            for (name_text, child_type), item in zip(lvtype.fields, values):
                name, raw = _text_view(name_text)
                child = _new_value(item, child_type)
                try:
                    _raise_status(library.csm_arg_value_cluster_append(result, name, child))
                finally:
                    library.csm_arg_value_release(child)
            completed = True
        finally:
            if not completed:
                library.csm_arg_value_release(result)
    elif code == types.TYPE_WAVEFORM and lvtype.sub_type == types.SUBTYPE_TIMESTAMP:
        stamp = datatypes.timestamp_of(data)
        result = library.csm_arg_value_timestamp(stamp.seconds, stamp.fraction)
    elif code == types.TYPE_WAVEFORM:
        stamp, dt, samples, error, attributes = types.waveform_parts(data)
        sample_type = types.LVArray(lvtype.element, 1)
        sample_value = _new_value(samples, sample_type)
        timestamp = _Timestamp(stamp.seconds, stamp.fraction)
        error_view, error_raw = _text_view(error.source)
        attribute_view, attribute_buffer = _bytes_view(attributes)
        try:
            result = library.csm_arg_value_waveform(
                ctypes.byref(timestamp), dt, sample_value, int(error.status), error.code,
                error_view, attribute_view.data, attribute_view.length)
        finally:
            library.csm_arg_value_release(sample_value)
    else:
        raise ArgumentFormatError("C 编解码不支持类型码 0x%02X" % code)
    if not result:
        _raise_status(-1)
    return result


def _check_array_shape(data, ndims):
    library = _library()

    def make_shape_value(value):
        if value is None or isinstance(value, (list, tuple)):
            result = library.csm_arg_value_array()
            if not result:
                _raise_status(-1)
            completed = False
            try:
                for item in (() if value is None else value):
                    child = make_shape_value(item)
                    try:
                        _raise_status(library.csm_arg_value_array_append(result, child))
                    finally:
                        library.csm_arg_value_release(child)
                completed = True
                return result
            finally:
                if not completed:
                    library.csm_arg_value_release(result)
        result = library.csm_arg_value_bool(0)
        if not result:
            _raise_status(-1)
        return result

    value_pointer = make_shape_value(data)
    try:
        dimensions = (ctypes.c_int64 * ndims)() if ndims else None
        _raise_status(library.csm_arg_checked_array_shape(
            value_pointer, ndims, dimensions))
    finally:
        library.csm_arg_value_release(value_pointer)


def _type_from_native(pointer):
    from .. import datatypes
    from ..lv_variant import lvtype as types

    library = _library()
    code = library.csm_arg_type_code(pointer)
    name_view = library.csm_arg_type_name(pointer)
    name = _read_view(name_view) or None
    if code == types.TYPE_NULL:
        result = types.LVNull(name)
    elif code == types.TYPE_BOOLEAN:
        result = types.LVBoolean(name)
    elif code in types.STRING_LIKE_TYPE_CODES:
        result = types.LVString(code, name)
    elif code == types.TYPE_REFNUM:
        result = types.LVRefnum(name)
    elif code == types.TYPE_VARIANT:
        result = types.LVVariant(name)
    elif code in types.ENUM_TYPE_CODES:
        count = library.csm_arg_type_enum_item_count(pointer)
        items = tuple(_read_view(library.csm_arg_type_enum_item(pointer, index))
                      for index in range(count))
        result = types.LVEnum(code, items, name)
    elif code == types.TYPE_ARRAY:
        element = _type_from_native(library.csm_arg_type_element(pointer))
        result = types.LVArray(element, library.csm_arg_type_ndims(pointer), name)
    elif code == types.TYPE_CLUSTER:
        count = library.csm_arg_type_field_count(pointer)
        fields = []
        for index in range(count):
            field_name = _read_view(library.csm_arg_type_field_name(pointer, index))
            field_type = _type_from_native(library.csm_arg_type_field_type(pointer, index))
            fields.append((field_name, field_type))
        error_fields = ("status", "code", "source")
        if tuple(field[0] for field in fields) == error_fields:
            result = types.LVCluster(fields, name, datatypes.LVError)
        else:
            result = types.LVCluster(fields, name)
    elif code == types.TYPE_WAVEFORM:
        subtype = library.csm_arg_type_subtype(pointer)
        if subtype == types.SUBTYPE_TIMESTAMP:
            result = types.LVTimestamp(name)
        elif subtype == types.SUBTYPE_WAVEFORM:
            element = _type_from_native(library.csm_arg_type_element(pointer))
            result = types.LVWaveform(element, name)
        else:
            raise ArgumentFormatError("C 库返回了未知的 0x54 子类型 0x%04X" % subtype)
    else:
        result = types.LVNumeric(code, name)
    return result


def _value_from_native(pointer, lvtype, prototype=None, api_string=False):
    from .. import datatypes
    from ..lv_variant import lvtype as types

    library = _library()
    code = lvtype.type_code
    if code == types.TYPE_NULL:
        return None
    if code == types.TYPE_BOOLEAN:
        return bool(library.csm_arg_value_bool_get(pointer))
    if code == types.TYPE_REFNUM and library.csm_arg_value_kind(pointer) == 5:
        return _read_view(library.csm_arg_value_string_get(pointer))
    if code in types.ENUM_TYPE_CODES or code in (
            types.TYPE_I8, types.TYPE_I16, types.TYPE_I32, types.TYPE_I64,
            types.TYPE_U8, types.TYPE_U16, types.TYPE_U32, types.TYPE_U64,
            types.TYPE_REFNUM):
        if library.csm_arg_value_is_unsigned(pointer):
            return int(library.csm_arg_value_uint64(pointer))
        return int(library.csm_arg_value_int64(pointer))
    if code in (types.TYPE_SGL, types.TYPE_DBL):
        return float(library.csm_arg_value_double(pointer))
    if code in (types.TYPE_CSG, types.TYPE_CDB):
        real = ctypes.c_double()
        imaginary = ctypes.c_double()
        library.csm_arg_value_complex_parts(pointer, ctypes.byref(real), ctypes.byref(imaginary))
        return complex(real.value, imaginary.value)
    if code in types.STRING_LIKE_TYPE_CODES:
        return _read_view(library.csm_arg_value_string_get(pointer))
    if code == types.TYPE_VARIANT:
        return _read_bytes(library.csm_arg_value_bytes_get(pointer))
    if code == types.TYPE_ARRAY:
        count = library.csm_arg_value_array_count(pointer)
        if lvtype.ndims > 1:
            child_type = types.LVArray(lvtype.element, lvtype.ndims - 1)
        else:
            child_type = lvtype.element
        return [
            _value_from_native(library.csm_arg_value_array_at(pointer, index), child_type,
                               api_string=api_string)
            for index in range(count)
        ]
    if code == types.TYPE_CLUSTER:
        values = [
            _value_from_native(
                library.csm_arg_value_cluster_at(pointer, index), field_type,
                _prototype_field(prototype, index, field_name), api_string)
            for index, (field_name, field_type) in enumerate(lvtype.fields)
        ]
        if lvtype.py_type is datatypes.LVError:
            return datatypes.LVError(*values)
        py_type = lvtype.py_type
        if py_type is None:
            py_type = types.namedtuple_type(lvtype.field_names())
        try:
            return py_type(*values)
        except TypeError as error:
            raise ArgumentFormatError("无法构造簇值 %s: %s" % (py_type.__name__, error))
    if code == types.TYPE_WAVEFORM and lvtype.sub_type == types.SUBTYPE_TIMESTAMP:
        timestamp = library.csm_arg_value_timestamp_get(pointer).contents
        value = datatypes.LVTimestamp(timestamp.seconds, timestamp.fraction)
        return value.to_datetime() if api_string else value
    if code == types.TYPE_WAVEFORM:
        waveform = library.csm_arg_value_waveform_get(pointer).contents
        sample_type = types.LVArray(lvtype.element, 1)
        samples = _value_from_native(waveform.samples, sample_type, api_string=api_string)
        stamp = datatypes.LVTimestamp(waveform.t0.seconds, waveform.t0.fraction)
        error_source = _read_view(waveform.error.source)
        error = datatypes.LVError(bool(waveform.error.status), waveform.error.code, error_source)
        attributes = _read_bytes(waveform.attributes)
        return datatypes.LVWaveform(stamp, waveform.dt, samples, error, attributes)
    raise ArgumentFormatError("C 库返回了不支持的类型码 0x%02X" % code)


def _prototype_field(prototype, index, name):
    if prototype is None:
        return None
    if isinstance(prototype, dict):
        return prototype.get(name)
    if hasattr(prototype, "_fields"):
        return getattr(prototype, prototype._fields[index])
    if isinstance(prototype, (list, tuple)) and index < len(prototype):
        return prototype[index]
    return None


def _validate_blob_decodable(library, blob):
    raw, _keepalive = _bytes_view(blob)
    value_pointer = ctypes.c_void_p()
    type_pointer = ctypes.c_void_p()
    attributes_pointer = ctypes.POINTER(_DecodedAttribute)()
    attribute_count = ctypes.c_size_t()
    try:
        _raise_status(library.csm_arg_decode_blob(
            raw.data, raw.length, 0, ctypes.byref(value_pointer), ctypes.byref(type_pointer),
            ctypes.byref(attributes_pointer), ctypes.byref(attribute_count)))
    finally:
        library.csm_arg_value_release(value_pointer)
        library.csm_arg_type_release(type_pointer)
        library.csm_arg_decoded_attributes_free(attributes_pointer, attribute_count)


def build_blob(value, lvtype=None, attributes=None):
    from ..lv_variant import lvtype as types

    if lvtype is None:
        lvtype = types.infer(value)
    library = _library()
    type_pointer = _new_type(lvtype)
    value_pointer = _new_value(value, lvtype)
    attribute_views = []
    keepalive = []
    for name_text, blob in attributes or ():
        name, name_raw = _text_view(name_text)
        blob_view, blob_buffer = _bytes_view(bytes(blob))
        attribute_views.append(_VariantAttributeView(name, blob_view))
        keepalive.extend((name_raw, blob_buffer))
    attribute_array = ((_VariantAttributeView * len(attribute_views))(*attribute_views)
                       if attribute_views else None)
    result = _OwnedBytes()
    try:
        _raise_status(library.csm_arg_build_blob(
            value_pointer, type_pointer, attribute_array, len(attribute_views),
            ctypes.byref(result)))
        blob = _read_bytes(result)
        _validate_blob_decodable(library, blob)
        return blob
    finally:
        library.csm_arg_value_release(value_pointer)
        library.csm_arg_type_release(type_pointer)
        library.csm_arg_bytes_free(ctypes.byref(result))


def decode_blob(data, offset=0):
    from .. import datatypes

    library = _library()
    raw, keepalive = _bytes_view(bytes(data))
    value_pointer = ctypes.c_void_p()
    type_pointer = ctypes.c_void_p()
    attributes_pointer = ctypes.POINTER(_DecodedAttribute)()
    attribute_count = ctypes.c_size_t()
    _raise_status(library.csm_arg_decode_blob(
        raw.data, raw.length, offset, ctypes.byref(value_pointer), ctypes.byref(type_pointer),
        ctypes.byref(attributes_pointer), ctypes.byref(attribute_count)))
    try:
        lvtype = _type_from_native(type_pointer)
        value = _value_from_native(value_pointer, lvtype)
        attributes = []
        for index in range(attribute_count.value):
            attribute = attributes_pointer[index]
            name = _read_owned_string(attribute.name)
            attr_type = _type_from_native(attribute.type)
            attr_value = _value_from_native(attribute.value, attr_type)
            attributes.append((name, attr_value, attr_type))
        return value, lvtype, attributes
    finally:
        library.csm_arg_value_release(value_pointer)
        library.csm_arg_type_release(type_pointer)
        library.csm_arg_decoded_attributes_free(attributes_pointer, attribute_count)


def parse_blob(data, offset=0):
    from .._lv_variant.blob import Variant

    library = _library()
    raw, keepalive = _bytes_view(bytes(data))
    parsed = _ParsedVariant()
    _raise_status(library.csm_arg_parse_blob(raw.data, raw.length, offset,
                                             ctypes.byref(parsed)))
    try:
        lvtype = _type_from_native(parsed.type)
        attributes = [
            (_read_view(parsed.attributes[index].name),
             _read_bytes(parsed.attributes[index].blob))
            for index in range(parsed.attribute_count)
        ]
        return Variant(lvtype, _read_bytes(parsed.data), parsed.data_offset,
                       attributes, parsed.size)
    finally:
        library.csm_arg_parsed_variant_free(ctypes.byref(parsed))


def split_blob(data, offset=0):
    library = _library()
    raw, keepalive = _bytes_view(bytes(data))
    type_pointer = ctypes.c_void_p()
    payload = _BytesView()
    _raise_status(library.csm_arg_split_blob(
        raw.data, raw.length, offset, ctypes.byref(type_pointer), ctypes.byref(payload)))
    try:
        return _type_from_native(type_pointer), _read_bytes(payload)
    finally:
        library.csm_arg_type_release(type_pointer)


def blob_size(data, offset=0):
    library = _library()
    raw, keepalive = _bytes_view(bytes(data))
    result = ctypes.c_size_t()
    _raise_status(library.csm_arg_blob_size(
        raw.data, raw.length, offset, ctypes.byref(result)))
    return result.value


def encode_data(value, lvtype):
    library = _library()
    type_pointer = _new_type(lvtype)
    value_pointer = _new_value(value, lvtype)
    result = _OwnedBytes()
    try:
        _raise_status(library.csm_arg_encode_data(
            type_pointer, value_pointer, ctypes.byref(result)))
        return _read_bytes(result)
    finally:
        library.csm_arg_value_release(value_pointer)
        library.csm_arg_type_release(type_pointer)
        library.csm_arg_bytes_free(ctypes.byref(result))


def decode_data(data, lvtype, offset=0):
    library = _library()
    type_pointer = _new_type(lvtype)
    raw, keepalive = _bytes_view(bytes(data))
    value_pointer = ctypes.c_void_p()
    next_offset = ctypes.c_size_t()
    try:
        _raise_status(library.csm_arg_decode_data(
            type_pointer, raw.data, raw.length, offset,
            ctypes.byref(value_pointer), ctypes.byref(next_offset)))
        return (_value_from_native(value_pointer, lvtype), next_offset.value)
    finally:
        if value_pointer:
            library.csm_arg_value_release(value_pointer)
        library.csm_arg_type_release(type_pointer)


def build_td(lvtype):
    library = _library()
    type_pointer = _new_type(lvtype)
    result = _OwnedBytes()
    try:
        _raise_status(library.csm_arg_build_td(type_pointer, ctypes.byref(result)))
        return _read_bytes(result)
    finally:
        library.csm_arg_type_release(type_pointer)
        library.csm_arg_bytes_free(ctypes.byref(result))


def build_record(lvtype, child_indices):
    library = _library()
    indices = []
    for index in child_indices:
        try:
            index = operator.index(index)
        except TypeError:
            raise ArgumentFormatError("子记录索引必须是整数")
        if not 0 <= index <= 65535:
            raise ArgumentFormatError("子记录索引超出 uint16 范围")
        indices.append(index)
    type_pointer = _new_type(lvtype)
    array = (ctypes.c_uint16 * len(indices))(*indices) if indices else None
    result = _OwnedBytes()
    try:
        _raise_status(library.csm_arg_build_record(
            type_pointer, array, len(indices), ctypes.byref(result)))
        return _read_bytes(result)
    finally:
        library.csm_arg_type_release(type_pointer)
        library.csm_arg_bytes_free(ctypes.byref(result))


def build_record_table(lvtype):
    library = _library()
    type_pointer = _new_type(lvtype)
    result = _OwnedBytes()
    count = ctypes.c_size_t()
    root = ctypes.c_size_t()
    try:
        _raise_status(library.csm_arg_build_record_table(
            type_pointer, ctypes.byref(result), ctypes.byref(count), ctypes.byref(root)))
        return _read_bytes(result), root.value, count.value
    finally:
        library.csm_arg_type_release(type_pointer)
        library.csm_arg_bytes_free(ctypes.byref(result))


def parse_record_table(data, offset, count):
    library = _library()
    try:
        count = operator.index(count)
    except TypeError:
        raise ArgumentFormatError("记录数必须是整数")
    if not 0 <= count <= 0xffffffff:
        raise ArgumentFormatError("记录数超出 uint32 范围")
    raw, keepalive = _bytes_view(bytes(data))
    type_pointer = ctypes.c_void_p()
    next_offset = ctypes.c_size_t()
    try:
        _raise_status(library.csm_arg_parse_record_table(
            raw.data, raw.length, offset, count,
            ctypes.byref(type_pointer), ctypes.byref(next_offset)))
        return _type_from_native(type_pointer), next_offset.value
    finally:
        if type_pointer:
            library.csm_arg_type_release(type_pointer)


def parse_td(data, offset=0):
    library = _library()
    raw, keepalive = _bytes_view(bytes(data))
    type_pointer = ctypes.c_void_p()
    next_offset = ctypes.c_size_t()
    _raise_status(library.csm_arg_parse_td(
        raw.data, raw.length, offset, ctypes.byref(type_pointer),
        ctypes.byref(next_offset)))
    try:
        return _type_from_native(type_pointer), next_offset.value
    finally:
        library.csm_arg_type_release(type_pointer)


def path_components(text):
    library = _library()
    view, raw = _text_view(text)
    result = _OwnedStringList()
    _raise_status(library.csm_arg_path_components(view, ctypes.byref(result)))
    try:
        return [_read_owned_string(result.items[index]) for index in range(result.count)]
    finally:
        library.csm_arg_str_list_free(ctypes.byref(result))


def components_to_path(components):
    library = _library()
    views = []
    keepalive = []
    for component in components:
        view, raw = _text_view(component)
        views.append(view)
        keepalive.append(raw)
    array = (_StringView * len(views))(*views) if views else None
    result = _OwnedString()
    _raise_status(library.csm_arg_components_to_path(array, len(views),
                                                     ctypes.byref(result)))
    try:
        return _read_owned_string(result)
    finally:
        library.csm_arg_str_free(ctypes.byref(result))


def convert_data_to_hexstr(data, lvtype=None, attributes=None):
    from ..lv_variant import lvtype as types

    if lvtype is None:
        lvtype = types.infer(data)
    library = _library()
    type_pointer = _new_type(lvtype)
    value_pointer = _new_value(data, lvtype)
    attribute_views = []
    keepalive = []
    for name_text, blob in attributes or ():
        name, name_raw = _text_view(name_text)
        blob_view, blob_buffer = _bytes_view(bytes(blob))
        attribute_views.append(_VariantAttributeView(name, blob_view))
        keepalive.extend((name_raw, blob_buffer))
    attribute_array = ((_VariantAttributeView * len(attribute_views))(*attribute_views)
                       if attribute_views else None)
    try:
        return _output_string(
            "csm_arg_convert_data_to_hexstr",
            (value_pointer, type_pointer, attribute_array, len(attribute_views)))
    finally:
        library.csm_arg_value_release(value_pointer)
        library.csm_arg_type_release(type_pointer)


def convert_hexstr_to_data(hex_string, with_type=False):
    library = _library()
    view, raw = _text_view(hex_string)
    class _HexStrResult(ctypes.Structure):
        _fields_ = [
            ("value", ctypes.c_void_p),
            ("type", ctypes.c_void_p),
            ("attributes", ctypes.POINTER(_DecodedAttribute)),
            ("attribute_count", ctypes.c_size_t),
        ]
    result = _HexStrResult()
    _raise_status(library.csm_arg_convert_hexstr_to_data(
        view, 1, ctypes.byref(result)))
    try:
        lvtype = _type_from_native(result.type)
        value = _value_from_native(result.value, lvtype)
        if not with_type:
            return value
        attributes = []
        for index in range(result.attribute_count):
            item = result.attributes[index]
            item_type = _type_from_native(item.type)
            attributes.append((_read_owned_string(item.name),
                               _value_from_native(item.value, item_type), item_type))
        return value, lvtype, attributes
    finally:
        library.csm_arg_hexstr_result_free(ctypes.byref(result))


def convert_data_to_api_string_arguments(data, lvtype=None):
    from ..lv_variant import lvtype as types

    inferred_type = lvtype is None
    if lvtype is None:
        lvtype = types.infer(data)
    library = _library()
    value_pointer = _new_value(data, lvtype)
    type_pointer = None if inferred_type else _new_type(lvtype)
    inferred_pointer = ctypes.c_void_p()
    try:
        if inferred_type:
            _raise_status(library.csm_arg_type_infer(
                value_pointer, ctypes.byref(inferred_pointer)))
        return _output_string(
            "csm_arg_convert_data_to_api_string_arguments",
            (value_pointer, inferred_pointer if inferred_type else type_pointer))
    finally:
        library.csm_arg_value_release(value_pointer)
        if inferred_pointer:
            library.csm_arg_type_release(inferred_pointer)
        if type_pointer:
            library.csm_arg_type_release(type_pointer)


def convert_timestamp_to_api_string(data, format_string):
    from ..lv_variant import lvtype as types

    library = _library()
    value_pointer = _new_value(data, types.TimestampType)
    try:
        view, raw = _text_view(format_string)
        return _output_string(
            "csm_arg_convert_timestamp_to_api_string_arguments", (value_pointer, view))
    finally:
        library.csm_arg_value_release(value_pointer)


def convert_float_to_api_string(data, precision):
    from ..lv_variant import lvtype as types

    try:
        precision = operator.index(precision)
    except TypeError:
        raise ArgumentFormatError("浮点精度必须是整数")
    if not 0 <= precision <= 32:
        raise ArgumentFormatError("浮点精度必须在 0 到 32 之间")
    library = _library()
    value_pointer = _new_value(data, types.DBL)
    try:
        return _output_string(
            "csm_arg_convert_float_to_api_string_arguments", (value_pointer, precision))
    finally:
        library.csm_arg_value_release(value_pointer)


def convert_api_string_arguments_to_data(string, lvtype, prototype=None):
    from ..lv_variant import lvtype as types

    library = _library()
    target_pointer = _new_type(lvtype)
    prototype_pointer = _new_value(prototype, lvtype) if prototype is not None else None
    view, raw = _text_view(string)
    value_pointer = ctypes.c_void_p()
    try:
        _raise_status(library.csm_arg_convert_api_string_arguments_to_data(
            view, target_pointer, prototype_pointer, ctypes.byref(value_pointer)))
        result = _value_from_native(value_pointer, lvtype, prototype, api_string=True)
        if lvtype.type_code == types.TYPE_WAVEFORM and lvtype.sub_type == types.SUBTYPE_WAVEFORM:
            result = result._replace(t0=result.t0.to_datetime())
        return result
    finally:
        if value_pointer:
            library.csm_arg_value_release(value_pointer)
        if prototype_pointer:
            library.csm_arg_value_release(prototype_pointer)
        library.csm_arg_type_release(target_pointer)

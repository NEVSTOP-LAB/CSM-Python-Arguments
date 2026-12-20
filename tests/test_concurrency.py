"""多线程并发调用的回归测试。"""

import threading

from csm.arguments import ErrorStr, HexStr, SafeStr, api_string, lv_variant
from csm.arguments._lv_variant import lvtype as lvtype_module
from csm.arguments.datatypes import LVError


def test_fixed_types_table_is_complete_after_import():
    """定长类型模板在导入期填满，运行期不再写入模块级字典。"""
    assert set(lvtype_module.FIXED_TYPES) == set(lvtype_module.FIXED_DATA_SIZE)


def test_numeric_of_returns_independent_copies_across_threads():
    """并发取定长类型时每个调用拿到独立副本，共享模板保持不变。"""
    codes = sorted(lvtype_module.FIXED_DATA_SIZE)
    templates_before = dict((code, (item.name, item.type_code))
                            for code, item in lvtype_module.FIXED_TYPES.items())
    barrier = threading.Barrier(8)
    results = [None] * 8
    errors = []

    def worker(index):
        barrier.wait()
        try:
            results[index] = [lvtype_module.numeric_of(code) for code in codes]
        except Exception as exc:  # pragma: no cover - 失败时收集线程内异常
            errors.append("%s: %s" % (type(exc).__name__, exc))

    threads = [threading.Thread(target=worker, args=(index,)) for index in range(8)]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join()

    assert errors == []
    for position, code in enumerate(codes):
        template = lvtype_module.FIXED_TYPES[code]
        items = [results[index][position] for index in range(8)]
        assert all(item == template for item in items)
        assert all(item is not template for item in items)
        assert len(set(id(item) for item in items)) == 8

    results[0][0].name = "changed"
    assert lvtype_module.FIXED_TYPES[codes[0]].name is None
    templates_after = dict((code, (item.name, item.type_code))
                           for code, item in lvtype_module.FIXED_TYPES.items())
    assert templates_after == templates_before


def test_codec_entries_are_safe_under_concurrent_calls():
    """各编码方案与类型推导在共享类型对象下并发调用结果稳定。"""
    value = {"name": "中文;value", "counts": [1, 2, 3], "ratio": 1.5}
    shared_type = lv_variant.cluster_of([
        ("name", lv_variant.String),
        ("counts", lv_variant.array_of(lv_variant.I32)),
        ("ratio", lv_variant.DBL),
    ])
    expected_hex = HexStr.convert_data_to_hexstr(value, shared_type)
    expected_value = HexStr.convert_hexstr_to_data(expected_hex, with_type=True)[0]
    expected_api_text = api_string.convert_data_to_api_string_arguments(value, shared_type)
    expected_blob = lv_variant.build_blob(value, shared_type)
    expected_error = LVError(True, -1, "boom")

    barrier = threading.Barrier(8)
    errors = []

    def worker():
        barrier.wait()
        try:
            for _ in range(30):
                assert SafeStr.make_string_arguments_safe("a,b;c") == "<SafeStr>a%2Cb%3Bc"
                assert SafeStr.revert_arguments_safe_string("<SafeStr>a%2Cb%3Bc") == "a,b;c"
                error_argument = ErrorStr.convert_error_to_argument(expected_error)
                assert ErrorStr.convert_argument_to_error(error_argument) == expected_error
                assert HexStr.convert_data_to_hexstr(value, shared_type) == expected_hex
                assert HexStr.convert_hexstr_to_data(
                    expected_hex, with_type=True)[0] == expected_value
                api_text = api_string.convert_data_to_api_string_arguments(value, shared_type)
                assert api_text == expected_api_text
                assert api_string.convert_api_string_arguments_to_data(
                    api_text, shared_type) == expected_value
                assert lv_variant.build_blob(value, shared_type) == expected_blob
                assert lv_variant.decode_blob(expected_blob)[0] == expected_value
                assert lv_variant.infer(1) == lv_variant.I32
                assert lv_variant.resolve_annotation("array[str]") == lv_variant.array_of(
                    lv_variant.String)
        except Exception as exc:  # pragma: no cover - 失败时收集线程内异常
            errors.append("%s: %s" % (type(exc).__name__, exc))

    threads = [threading.Thread(target=worker) for _ in range(8)]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join()

    assert errors == []
    assert lv_variant.I32.name is None
    assert lv_variant.String.name is None
    assert lv_variant.DBL.name is None

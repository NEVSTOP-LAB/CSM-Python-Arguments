"""variant 二进制编解码与 LabVIEW 实测样本的一致性测试。"""

import pytest

import labview_samples as samples
from csm.arguments import datatypes as dt
from csm.arguments import lv_variant as V
from csm.arguments.errors import ArgumentFormatError


def test_record_table_round_trip():
    lvtype = V.LVCluster([("a", V.I32), ("b", V.String)])
    records, root, count = V.build_record_table(lvtype)
    parsed, offset = V.parse_record_table(b"x" + records, 1, count)
    assert root == count - 1
    assert offset == len(records) + 1
    assert V.build_td(parsed) == V.build_td(lvtype)
    assert V.build_record(V.I32) == V.build_record_table(V.I32)[0]
    with pytest.raises(ArgumentFormatError):
        V.parse_record_table(records[:-1], 0, count)
    with pytest.raises(ArgumentFormatError):
        V.build_record(V.LVArray(V.I32, 1), [65536])


@pytest.mark.parametrize("sample", samples.SAMPLES, ids=lambda s: s["key"])
def test_blob_matches_labview(sample):
    """编码结果与 LabVIEW `Flatten To String` 的字节完全一致。"""
    assert V.build_blob(sample["value"], sample["lvtype"]) == sample["blob"]


@pytest.mark.parametrize("sample", samples.SAMPLES, ids=lambda s: s["key"])
def test_type_descriptor_matches_labview(sample):
    """独立形式 TD 与 LabVIEW `Variant To Flattened String` 的 type string 一致。"""
    assert V.build_td(sample["lvtype"]) == sample["td"]


@pytest.mark.parametrize("sample", samples.SAMPLES, ids=lambda s: s["key"])
def test_data_area_matches_labview(sample):
    """数据区与 LabVIEW 输出一致，且能从 blob 中切分出来。"""
    parsed = V.parse_blob(sample["blob"])
    assert parsed.data == sample["data"]
    assert parsed.size == len(sample["blob"])


@pytest.mark.parametrize("sample", samples.SAMPLES, ids=lambda s: s["key"])
def test_decode_round_trip(sample):
    """解码 LabVIEW 生成的 blob 得到原值。"""
    value, lvtype, attributes = V.decode_blob(sample["blob"])
    assert value == sample["value"]
    assert attributes == []


@pytest.mark.parametrize("sample", samples.SAMPLES, ids=lambda s: s["key"])
def test_encode_decode_round_trip(sample):
    """编码后再解码得到原值。"""
    blob = V.build_blob(sample["value"], sample["lvtype"])
    value, _lvtype, _attributes = V.decode_blob(blob)
    assert value == sample["value"]


def test_blob_size_matches_parse():
    """`blob_size` 与 `parse_blob` 得到同一长度。"""
    for sample in samples.SAMPLES:
        assert V.blob_size(sample["blob"], 0) == len(sample["blob"])


def test_nested_variant_round_trip():
    """嵌套 variant 的值与类型可往返。"""
    inner = V.build_blob(1, V.I32.named("inner"))
    blob = V.build_blob(inner, V.Variant.named("v"))
    value, lvtype, _attributes = V.decode_blob(blob)
    assert lvtype.type_code == V.lvtype.TYPE_VARIANT
    assert value == inner


def test_attributes_round_trip():
    """variant 属性可往返。"""
    attribute_blob = V.build_blob(7, V.I32)
    blob = V.build_blob(1, V.I32, attributes=[("at", attribute_blob)])
    parsed = V.parse_blob(blob)
    assert [name for name, _ in parsed.attributes] == ["at"]
    value, _lvtype, attributes = V.decode_blob(blob)
    assert value == 1
    assert attributes == [("at", 7, V.I32)]


def test_empty_variant():
    """空 variant 的类型码为 Null、数据区为空。"""
    blob = V.build_blob(None, V.Null)
    assert blob == dt.EMPTY_VARIANT_BLOB
    value, lvtype, _attributes = V.decode_blob(blob)
    assert value is None
    assert lvtype.type_code == V.lvtype.TYPE_NULL


def test_path_components_round_trip():
    """路径文本与 LabVIEW 路径分量的互转。"""
    assert V.path_components("C:\\temp\\a.txt") == ["C", "temp", "a.txt"]
    assert V.components_to_path(["C", "temp", "a.txt"]) == "C:\\temp\\a.txt"
    assert V.path_components("/usr/local/bin") == ["usr", "local", "bin"]


def test_timestamp_helpers():
    """时间戳与 datetime 互转。"""
    moment = dt.LVTimestamp(1, 0x8000000000000000)
    assert moment.to_seconds() == 1.5
    assert dt.timestamp_of(1.5) == moment
    assert moment.to_datetime().year == 1904
    assert dt.LVTimestamp.from_datetime(moment.to_datetime()).to_seconds() == 1.5


def test_infer_types():
    """按 Python 值推导 LabVIEW 类型。"""
    assert V.infer(True) is V.Boolean
    assert V.infer(1) is V.I32
    assert V.infer(1.0) is V.DBL
    assert V.infer("a") is V.String
    assert V.infer([1, 2]).element is V.I32
    assert V.infer([[1, 2], [3, 4]]).ndims == 2


def test_infer_namedtuple_cluster():
    """NamedTuple 推导为带字段名与字段类型的簇。"""
    cluster = V.infer(dt.LVError(True, -1, "src"))
    assert [name for name, _ in cluster.fields] == ["status", "code", "source"]
    assert cluster.py_type is dt.LVError
    blob = V.build_blob(dt.LVError(True, -1, "src"))
    value, _lvtype, _attributes = V.decode_blob(blob)
    assert value == dt.LVError(True, -1, "src")


def test_waveform_round_trip():
    """波形值可往返。"""
    value = dt.LVWaveform(t0=dt.LVTimestamp(0, 0), dt=0.25, Y=[1.0, 2.0, 3.0])
    blob = V.build_blob(value, V.waveform_of())
    decoded, _lvtype, _attributes = V.decode_blob(blob)
    assert decoded.dt == 0.25
    assert list(decoded.Y) == [1.0, 2.0, 3.0]


def test_waveform_array_round_trip():
    """波形数组元素长度各异时按顺序解析，可正确往返。"""
    first = dt.LVWaveform(t0=dt.LVTimestamp(0, 0), dt=0.1, Y=[1.0],
                          error=dt.LVError(False, 0, ""),
                          attributes=dt.EMPTY_VARIANT_BLOB)
    second_attributes = V.build_blob(7, V.I32)
    second = dt.LVWaveform(t0=dt.LVTimestamp(10, 0), dt=0.5, Y=[1.0, 2.0, 3.0],
                           error=dt.LVError(True, -5, "bad waveform"),
                           attributes=second_attributes)
    lvtype = V.array_of(V.waveform_of())
    blob = V.build_blob([first, second], lvtype)
    decoded, decoded_type, _attributes = V.decode_blob(blob)
    assert decoded_type.type_code == V.lvtype.TYPE_ARRAY
    assert len(decoded) == 2
    assert list(decoded[0].Y) == [1.0]
    assert decoded[0].error == dt.LVError(False, 0, "")
    assert decoded[0].attributes == dt.EMPTY_VARIANT_BLOB
    assert list(decoded[1].Y) == [1.0, 2.0, 3.0]
    assert decoded[1].error == dt.LVError(True, -5, "bad waveform")
    assert decoded[1].attributes == second_attributes


def test_unsupported_type_code_raises():
    """未知类型码抛出 ValueError。"""
    with pytest.raises(ValueError):
        V.parse_td(bytes.fromhex("00040099"), 0)


def test_bad_cookie_raises():
    """cookie 不匹配时抛出 ValueError。"""
    with pytest.raises(ValueError):
        V.parse_blob(bytes.fromhex("0000000000000001"))

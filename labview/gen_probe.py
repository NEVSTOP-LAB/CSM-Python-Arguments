#!/usr/bin/env python
"""Generate an AIXML probe VI that flattens LabVIEW values to readable hex strings.

Each case describes one LabVIEW constant. The generated VI, for every case, wires

    Constant -> To Variant -> Flatten To String            -> <key> blob hex
    Constant -> To Variant -> Variant To Flattened String  -> <key> data hex
                                                           -> <key> td   hex

so the flattened variant blob, the data area and the type-descriptor words can be
compared against the Python codec without reading byte arrays out of LabVIEW.

Usage:  python gen_probe.py <spec.json> <out.xml> <vi-name>
"""

import json
import sys

ORD_NAME = "byte order (0\\3Abig-endian\\2C network order)"
ORD_TYPE = "uint16{big-endian\\2C network order,native\\2C host order,little-endian}"
FMT_BYTES = "%02X"
FMT_WORDS = "%04X"


def _escape(value):
    return (value.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
            .replace('"', "&quot;"))


def _escape_value(value):
    """XML-escape a value literal; a literal backslash is written doubled."""
    return _escape(value.replace("\\", "\\\\"))


class Emitter(object):
    def __init__(self, vi_name, description):
        self.buf = ['<VI _name="%s" description="%s">' % (_escape(vi_name), _escape(description))]
        self.uid = 1000

    def next_uid(self):
        self.uid += 1
        return self.uid

    def constant(self, net, typ, value="", name=""):
        label = ' _name="%s"' % _escape(name) if name else ""
        self.buf.append(
            '  <Constant%s outputs="value:%s" type="%s" uid="%d" uid_parent="root" value="%s"/>'
            % (label, net, typ, self.next_uid(), _escape_value(value)))

    def node(self, name, inputs, outputs):
        self.buf.append(
            '  <Node _name="%s" inputs="%s" outputs="%s" uid="%d" uid_parent="root"/>'
            % (name, inputs, outputs, self.next_uid()))

    def indicator(self, name, typ, net, value="[]"):
        self.buf.append(
            '  <Indicator _name="%s" inputs="value:%s" type="%s" uid="%d" uid_parent="root" value="%s"/>'
            % (_escape(name), net, typ, self.next_uid(), _escape(value)))

    def finish(self):
        self.buf.append("</VI>")
        return "\n".join(self.buf) + "\n"


def emit(vi_name, cases, description):
    out = Emitter(vi_name, description)
    out.constant("ord.c", ORD_TYPE, "0", name="ord")
    out.constant("empty.c", "string", "")
    out.constant("fmtb.c", "string", FMT_BYTES)
    out.constant("fmtw.c", "string", FMT_WORDS)

    for case in cases:
        out.constant("%s.c" % case["key"], case["type"], case.get("value", ""), case.get("name", ""))

    def hex_of(source, target):
        out.node("String To Byte Array", "string:%s" % source, "unsigned byte array:%s.b" % target)
        out.node("Array To Spreadsheet String",
                 "format string:fmtb.c,array:%s.b,delimiter (Tab):empty.c" % target,
                 "spreadsheet string:%s" % target)

    def words_of(source, target):
        out.node("Array To Spreadsheet String",
                 "format string:fmtw.c,array:%s,delimiter (Tab):empty.c" % source,
                 "spreadsheet string:%s" % target)

    for case in cases:
        out.node("To Variant", "anything:%s.c" % case["key"], "Variant:%s.v" % case["key"])

    for case in cases:
        key = case["key"]
        out.node("Flatten To String", "anything:%s.v,%s:ord.c" % (key, ORD_NAME),
                 "data string:%s.f" % key)
        out.node("Variant To Flattened String", "Variant:%s.v" % key,
                 "type string:%s.words,data string:%s.d" % (key, key))

    for case in cases:
        key = case["key"]
        hex_of("%s.f" % key, "%s.blob" % key)
        hex_of("%s.d" % key, "%s.data" % key)
        words_of("%s.words" % key, "%s.td" % key)

    for case in cases:
        key = case["key"]
        out.indicator("%s blob" % key, "string", "%s.blob" % key, value="")
        out.indicator("%s data" % key, "string", "%s.data" % key, value="")
        out.indicator("%s td" % key, "string", "%s.td" % key, value="")

    return out.finish()


def main(argv):
    spec_path, out_path, vi_name = argv[1], argv[2], argv[3]
    with open(spec_path, "r", encoding="utf-8") as handle:
        spec = json.load(handle)
    xml = emit(vi_name, spec["cases"], spec.get("description", "CSM arguments probe"))
    with open(out_path, "w", encoding="utf-8") as handle:
        handle.write(xml)
    print("wrote %s (%d cases)" % (out_path, len(spec["cases"])))


if __name__ == "__main__":
    main(sys.argv)

#!/usr/bin/env python
"""Generate an AIXML probe VI that calls library VIs and reads their outputs as strings.

Each case names one Call target, its input constants and the output to read. Array
outputs are routed through `Array To Spreadsheet String` so the value crosses back as
plain text instead of an XML array listing.

Usage:  python gen_call_probe.py <spec.json> <out.xml> <vi-name>
"""

import json
import sys

ORD_NAME = "byte order (0\\3Abig-endian\\2C network order)"
ORD_TYPE = "uint16{big-endian\\2C network order,native\\2C host order,little-endian}"
FMT_STRING = "%s"
FMT_BYTES = "%02X"


def _escape(value):
    return (value.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
            .replace('"', "&quot;"))


def _escape_value(value):
    return _escape(value.replace("\\", "\\\\"))


def _escape_term(name):
    """转义端子名中的分隔符：`:` 与 `,`。"""
    return name.replace(":", "\\3A").replace(",", "\\2C")


class Emitter(object):
    def __init__(self, vi_name, description):
        self.buf = ['<VI _name="%s" description="%s">' % (_escape(vi_name), _escape(description))]
        self.uid = 2000

    def next_uid(self):
        self.uid += 1
        return self.uid

    def constant(self, net, typ, value="", name="", literal=False):
        label = ' _name="%s"' % _escape(name) if name else ""
        text = _escape(value) if literal else _escape_value(value)
        self.buf.append(
            '  <Constant%s outputs="value:%s" type="%s" uid="%d" uid_parent="root" value="%s"/>'
            % (label, net, typ, self.next_uid(), text))

    def call(self, target, inputs, outputs):
        parts = ['target="%s"' % _escape(target)]
        if inputs:
            parts.append('inputs="%s"' % inputs)
        if outputs:
            parts.append('outputs="%s"' % outputs)
        parts.append('uid="%d" uid_parent="root"' % self.next_uid())
        self.buf.append('  <Call %s/>' % " ".join(parts))

    def node(self, name, inputs, outputs, fields=""):
        extra = ' fields="%s"' % fields if fields else ""
        self.buf.append(
            '  <Node _name="%s"%s inputs="%s" outputs="%s" uid="%d" uid_parent="root"/>'
            % (name, extra, inputs, outputs, self.next_uid()))

    def indicator(self, name, typ, net, value="[]"):
        self.buf.append(
            '  <Indicator _name="%s" inputs="value:%s" type="%s" uid="%d" uid_parent="root" value="%s"/>'
            % (_escape(name), net, typ, self.next_uid(), _escape_value(value)))

    def finish(self):
        self.buf.append("</VI>")
        return "\n".join(self.buf) + "\n"


def emit(vi_name, cases, description):
    out = Emitter(vi_name, description)
    out.constant("pipe.c", "string", "|")
    out.constant("empty.c", "string", "")
    out.constant("fmt.c", "string", FMT_STRING)
    out.constant("fmtb.c", "string", FMT_BYTES)
    out.constant("ord0.c", ORD_TYPE, "0")

    for case in cases:
        key = case["key"]
        inputs = []
        for index, item in enumerate(case.get("constants", ())):
            net = "%s.in%d" % (key, index)
            if "imag" in item:
                real_net = "%s.re%d" % (key, index)
                imag_net = "%s.im%d" % (key, index)
                complex_net = "%s.complex%d" % (key, index)
                out.constant(real_net, item.get("type", "double"), item.get("value", "0"))
                out.constant(imag_net, item.get("type", "double"), item["imag"])
                out.node("Re/Im To Complex",
                         "x:%s,y:%s" % (real_net, imag_net),
                         "x + iy:%s" % complex_net)
                net = complex_net
            else:
                out.constant(net, item.get("type", "string"), item.get("value", ""),
                             item.get("label", ""), item.get("literal", False))
            if item.get("toVariant"):
                variant = "%s.var%d" % (key, index)
                out.node("To Variant", "anything:%s" % net, "Variant:%s" % variant)
                net = variant
            inputs.append("%s:%s" % (_escape_term(item["name"]), net))
        outputs = []
        for index, item in enumerate(case.get("outputs", ())):
            net = "%s.raw%d" % (key, index) if item.get("raw") else "%s.out%d" % (key, index)
            outputs.append("%s:%s" % (_escape_term(item["name"]), net))
        out.call(case["target"], ",".join(inputs), ",".join(outputs))

        for index, item in enumerate(case.get("outputs", ())):
            source = "%s.raw%d" % (key, index) if item.get("raw") else "%s.out%d" % (key, index)
            if item.get("flatten"):
                flat = "%s.flat%d" % (key, index)
                out.node("Flatten To String",
                         "anything:%s,%s:ord0.c" % (source, ORD_NAME),
                         "data string:%s" % flat)
                source = flat
            if item.get("asText"):
                text = "%s.text%d" % (key, index)
                out.node("Array To Spreadsheet String",
                         "format string:fmt.c,array:%s,delimiter (Tab):pipe.c" % source,
                         "spreadsheet string:%s" % text)
                out.indicator("%s %s" % (key, index), "string", text, value="")
            elif item.get("flatten"):
                text = "%s.text%d" % (key, index)
                out.node("String To Byte Array", "string:%s" % source, "unsigned byte array:%s.b" % text)
                out.node("Array To Spreadsheet String",
                         "format string:fmtb.c,array:%s.b,delimiter (Tab):empty.c" % text,
                         "spreadsheet string:%s" % text)
                out.indicator("%s %s" % (key, index), "string", text, value="")
            else:
                out.indicator("%s %s" % (key, index), item.get("type", "string"), source, value="")

    return out.finish()


def main(argv):
    spec_path, out_path, vi_name = argv[1], argv[2], argv[3]
    with open(spec_path, "r", encoding="utf-8") as handle:
        spec = json.load(handle)
    xml = emit(vi_name, spec["cases"], spec.get("description", "CSM codec probe"))
    with open(out_path, "w", encoding="utf-8") as handle:
        handle.write(xml)
    print("wrote %s (%d cases)" % (out_path, len(spec["cases"])))


if __name__ == "__main__":
    main(sys.argv)

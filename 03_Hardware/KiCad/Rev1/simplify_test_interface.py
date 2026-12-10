"""Patch test points in a saved KiCad schematic and PCB copy."""
from collections import Counter
from pathlib import Path
import re
import sys
from tempfile import TemporaryDirectory
import xml.etree.ElementTree as ET

import pcbnew as p

from extend_rev13_pcb import objects, point, reference
from footprint_standard import add_native_pin_label, apply_native_fields
import drawing as d

REMOVE = {"TP6": (224.79, 40.64, 45.72), "TP8": (261.62, 40.64, 45.72),
          "TP12": (240.03, 72.39, 77.47), "TP13": (257.81, 72.39, 77.47)}
ROW = {"TP7": "GND", "TP10": "SDA", "TP11": "SCL", "TP20": "UART_TX", "TP21": "UART_RX"}
THERM = {"TP22": "CHG_TS", "TP23": "GND"}
PAD = "TestPoint:TestPoint_Pad_D1.5mm"
GROUP = "16 Bottom bench test"
STOCK = Path("C:/Program Files/KiCad/10.0/share/kicad/footprints/TestPoint.pretty")


def patch_text(path, edit):
    old = path.read_bytes().decode()
    new = old
    for a, b, replacement in sorted(edit, reverse=True):
        new = new[:a] + replacement + new[b:]
    path.write_bytes(new.encode())


def uid(block):
    return re.search(r'\(uuid\s+"?([\da-f-]{36})', block)[1]


def is_symbol(block):
    return re.match(r"\(symbol\s", block) is not None


def schematic(root):
    from frozen_design import check_output_directory
    check_output_directory(root)
    ui = root / "04_UI_Test.kicad_sch"
    edits, removed = [], Counter()
    for a, b, block in objects(ui.read_bytes().decode()):
        ref = reference(block) if is_symbol(block) else None
        if ref in REMOVE:
            edits.append((a, b, ""))
            removed[ref, "symbol"] += 1
        elif ref in ("TP7", "TP10", "TP11"):
            assert block.count("TestPoint_Pad_D1.0mm") == 1
            edits.append((a, b, block.replace("TestPoint_Pad_D1.0mm", "TestPoint_Pad_D1.5mm")))
        elif block.startswith(("(wire", "(global_label")):
            for key, (x, y1, y2) in REMOVE.items():
                if block.startswith("(wire") and re.findall(r"\(xy ([\d.]+) ([\d.]+)\)", block) == [
                    (str(x), str(y1)), (str(x), str(y2))
                ]:
                    edits.append((a, b, ""))
                    removed[key, "wire"] += 1
                if block.startswith("(global_label") and f"(at {x} {y2} 180)" in block:
                    edits.append((a, b, ""))
                    removed[key, "label"] += 1
    assert removed == Counter({(r, k): 1 for r in REMOVE for k in ("symbol", "wire", "label")})
    patch_text(ui, edits)

    charge = root / "05_Charge_Service.kicad_sch"
    raw = charge.read_bytes().decode()
    blocks = list(objects(raw))
    assert not any(is_symbol(b) and reference(b) in THERM for _, _, b in blocks)
    d.FILES += ("05_Charge_Service",)
    d.TITLES += ("USB-C charging and service access",)
    parts = {ref: (ref, val, PAD, 0, 0, [("1", "~", "passive", THERM[ref])], [], False, False)
             for ref, val in (("TP22", "Pack NTC lead"), ("TP23", "Pack NTC return"))}
    s = d.Sheet(4, parts, set(), {})
    s.name += "_Restore_Thermistor"
    s.place("TP22", 175, 63)
    s.place("TP23", 196, 63)
    s.wire("TP22.1", (175, 69), (181, 69))
    s.name_net("CHG_TS", (181, 69))
    s.wire("TP23.1", (196, 69))
    s.name_net("GND", (196, 69))
    s.text(173, 75, "Attach the thermistor to the cell. Do not bypass TS.")
    s.finish()
    a, b, lib = next(v for v in blocks if v[2].startswith("(lib_symbols"))
    edits = [(raw.rfind(")"), raw.rfind(")"), "\n" + "\n".join(s.page) + "\n")]
    if '(symbol "Connector:TestPoint"' not in lib:
        edits.append((b - 1, b - 1, "\n" + d.stock("Connector:TestPoint")[0] + "\n"))
    patch_text(charge, edits)


def net_data(path):
    d = ET.parse(path)
    return (
        {c.get("ref"): c for c in d.findall("./components/comp")},
        {(n.get("ref"), n.get("pin")): net.get("name") for net in d.findall("./nets/net") for n in net},
    )


def path_for(comp):
    path = p.KIID_PATH()
    for v in (comp.find("sheetpath").get("tstamps") + comp.findtext("tstamps")).strip("/").split("/"):
        path.push_back(p.KIID(v))
    return path


def board(root):
    from frozen_design import check_output_directory
    check_output_directory(root)
    before, oldnet = net_data(root / "Before.net.xml")
    after, newnet = net_data(root / "After.net.xml")
    assert before.keys() - after.keys() == REMOVE.keys()
    assert after.keys() - before.keys() == THERM.keys()
    assert all(newnet[k] == v for k, v in oldnet.items() if k[0] not in REMOVE)
    assert newnet["TP22", "1"] == newnet["U1", "3"] and newnet["TP23", "1"] == "GND"
    path = root / "Wing_Rev1.kicad_pcb"
    raw = path.read_bytes().decode()
    pcb = p.LoadBoard(str(path))
    scope = set(REMOVE) | set(ROW) | set(THERM)
    all_fp = {r: [f for f in pcb.GetFootprints() if f.GetReference() == r] for r in scope}
    assert all(len(v) == (2 if r in ("TP20", "TP21") else 1) for r, v in all_fp.items())
    targets = {f.m_Uuid.AsString() for v in all_fp.values() for f in v}
    # Confirm all pressure copper is a single branch from U4 to TP13.
    pressure = [t for t in pcb.GetTracks() if t.GetNetname() == "PRESS_INT"]
    assert len(pressure) == 7 and all(t.GetClass() == "PCB_TRACK" and t.GetLayer() == p.F_Cu for t in pressure)
    fmt = lambda q: q.Format()
    edges = [(fmt(t.GetStart()), fmt(t.GetEnd())) for t in pressure]
    degrees = Counter(q for edge in edges for q in edge)
    pad_coords = {f.GetReference(): fmt(z.GetPosition()) for f in pcb.GetFootprints()
                  for z in f.Pads() if z.GetNetname() == "PRESS_INT"}
    assert {q for q, n in degrees.items() if n == 1} == {pad_coords["U4"], pad_coords["TP13"]}
    assert set(degrees.values()) == {1, 2} and pad_coords["U5"] not in degrees
    live = {pad_coords["U4"]}
    for _ in edges:
        for x, y in edges:
            if x in live or y in live:
                live.update((x, y))
    assert set(degrees) == live
    assert not any(t.GetNetname() in ("ACC_INT", "SYS_IN", "VBAT") for t in pcb.GetTracks())
    cut = {t.m_Uuid.AsString() for t in pressure}
    old_groups = set()
    group = p.PCB_GROUP(pcb)
    group.SetName(GROUP)
    pcb.Add(group)

    def detach(f):
        g = f.GetParentGroup()
        if g:
            old_groups.add(g.GetName())
            g.RemoveItem(f)

    for r in REMOVE:
        f, = all_fp[r]
        detach(f)
        pcb.Remove(f)
    for i, (r, net) in enumerate(ROW.items()):
        candidates = all_fp[r]
        old = next((f for f in candidates if f.IsFlipped()), candidates[0])
        for duplicate in candidates:
            detach(duplicate)
            if duplicate.m_Uuid.AsString() != old.m_Uuid.AsString():
                assert not any(t.GetStart() == duplicate.GetPosition() or t.GetEnd() == duplicate.GetPosition()
                               for t in pcb.GetTracks())
                pcb.Remove(duplicate)
        if r in ("TP7", "TP10", "TP11"):
            f = p.FootprintLoad(str(STOCK), "TestPoint_Pad_D1.5mm")
            f.SetFPID(p.LIB_ID("TestPoint", "TestPoint_Pad_D1.5mm"))
            f.SetReference(r)
            f.SetValue(old.GetValue())
            pcb.Remove(old)
            pcb.Add(f)
            f.SetAttributes(old.GetAttributes())
            f.Flip(f.GetPosition(), p.FLIP_DIRECTION_LEFT_RIGHT)
            old_pad, = old.Pads()
            pad, = f.Pads()
            pad.SetNet(old_pad.GetNet())
            pad.SetPinFunction(old_pad.GetPinFunction())
            pad.SetPinType(old_pad.GetPinType())
        else:
            f = old
            # The imported bottom copies use a value field for their signal legend.
            f.Value().SetVisible(False)
        f.SetPath(path_for(after[r]))
        x, y = 118.885 + i * 2.54, 118.25
        f.SetPosition(point(x, y))
        apply_native_fields(f, point(x, y - 2.8), 90)
        add_native_pin_label(f, net, point(x, y - (8.0 if i >= 3 else 6.75)))
        for text in f.GraphicalItems():
            if text.GetClass() == "PCB_TEXT" and text.GetText() == net:
                text.SetTextAngleDegrees(90)
        group.AddItem(f)
        pad, = f.Pads()
        assert pad.GetNetname() == newnet[r, "1"] and pad.GetSize() == point(1.5, 1.5)
        assert pad.GetLayerSet().Contains(p.B_Mask) and not pad.GetLayerSet().Contains(p.B_Paste)
        if r in ("TP10", "TP11"):
            # The old I2C tracks still reach the enlarged pad copper.
            assert any(t.GetLayer() == p.B_Cu and t.GetNetname() == net and
                       (pad.HitTest(t.GetStart()) or pad.HitTest(t.GetEnd())) for t in pcb.GetTracks())
    for r in THERM:
        f, = all_fp[r]
        f.SetPath(path_for(after[r]))
        pad, = f.Pads()
        assert pad.GetNetname() == newnet[r, "1"]

    with TemporaryDirectory() as tmp:
        out = Path(tmp) / "test.kicad_pcb"
        assert p.SaveBoard(str(out), pcb)
        blocks = [v for _, _, v in objects(out.read_bytes().decode())]
    group_names = old_groups | {GROUP}
    def group_name(b):
        m = re.match(r'\(group "([^"]+)"', b)
        return m[1] if m else None
    insert = [b for b in blocks if b.startswith("(footprint ") and reference(b) in set(ROW) | set(THERM)
              or group_name(b) in group_names]
    assert len(insert) == len(ROW) + len(THERM) + len(group_names)
    edits = [(a, b, "") for a, b, item in objects(raw)
             if ((re.match(r"\((segment|arc|via|footprint)\s", item) and uid(item) in cut | targets)
                 or group_name(item) in old_groups)]
    at = raw.rfind(")")
    edits.append((at, at, "".join("\t" + b + "\n" for b in insert)))
    patch_text(path, edits)
    done = p.LoadBoard(str(path))
    assert len(done.GetTracks()) == len(pcb.GetTracks()) - 7
    assert sorted(f.GetReference() for f in done.GetFootprints() if f.GetReference() in scope) == sorted(set(ROW) | set(THERM))


if __name__ == "__main__":
    {"schematic": schematic, "board": board}[sys.argv[1]](Path(sys.argv[2]).resolve())

"""Make a placement candidate while preserving the human PCB copper objects."""
from pathlib import Path
import re
import sys
from tempfile import TemporaryDirectory
import xml.etree.ElementTree as ET

import pcbnew as p

from add_sw1_h3 import TOKENS
from footprint_standard import add_native_pin_label, apply_native_fields

ROOT = Path(__file__).resolve().parent
STOCK = Path("C:/Program Files/KiCad/10.0/share/kicad/footprints")
PLACES = {
    "J1": (155.9, 106.9, 90), "U1": (153.5, 115.4, 0),
    "C60": (151.0, 111.8, 90), "C61": (153.55, 118.35, 0),
    "R60": (151.1, 102.7, 90), "R61": (151.05, 106.3, 90),
    "R62": (153.55, 121.5, 0), "R63": (151.0, 119.4, 90),
    "R64": (157.0, 115.75, 0), "R65": (156.9, 118.1, 0),
    "D4": (157.0, 113.4, 0), "C59": (126.05, 107.7, 0),
    "TP20": (126.35, 106.0, 0), "TP21": (133.45, 106.0, 0),
    "TP22": (156.6, 120.15, 0), "TP23": (156.6, 122.7, 0),
}


def point(x, y):
    return p.VECTOR2I(p.FromMM(x), p.FromMM(y))


def objects(source):
    depth = 0
    for token in TOKENS.finditer(source):
        if token[0] == "(":
            if depth == 1:
                start = token.start()
            depth += 1
        elif token[0] == ")":
            depth -= 1
            if depth == 1:
                yield start, token.end(), source[start:token.end()]


def reference(block):
    return re.search(r'\(property\s+"Reference"\s+"([^"]+)"', block)[1]


def update(source, target):
    from frozen_design import check_output_file
    check_output_file(target)
    board = p.LoadBoard(str(source))
    parsed = ET.parse(ROOT / "Rev1.3.net.xml")
    comps = {c.get("ref"): c for c in parsed.findall("./components/comp")}
    nets = {(n.get("ref"), n.get("pin")): (net.get("name"), n)
            for net in parsed.findall("./nets/net") for n in net}

    def board_net(name):
        known = board.FindNet(name)
        if known:
            return known
        item = p.NETINFO_ITEM(board, name)
        board.Add(item)
        return item

    def pad_net(ref, pad):
        name, node = nets[ref, pad.GetNumber()]
        pad.SetNet(board_net(name))
        pad.SetPinFunction(node.get("pinfunction", ""))
        pad.SetPinType(node.get("pintype", ""))

    old_fp = {f.GetReference(): f for f in board.GetFootprints()}
    j2 = old_fp["J2"]
    j2.Flip(j2.GetPosition(), p.FLIP_DIRECTION_LEFT_RIGHT)
    j2.SetOrientationDegrees(90)
    j2.SetPosition(point(155.0, 116.5))
    j2.Reference().SetPosition(point(155.0, 113.6))
    for ref, (x, y, angle) in PLACES.items():
        comp = comps[ref]
        lib, name = comp.findtext("footprint").split(":")
        directory = (ROOT if lib == "WingRev1" else STOCK) / (lib + ".pretty")
        fp = p.FootprintLoad(str(directory), name)
        fp.SetFPID(p.LIB_ID(lib, name))
        fp.SetReference(ref)
        fp.SetValue(comp.findtext("value"))
        path = p.KIID_PATH()
        for identifier in (comp.find("sheetpath").get("tstamps") + comp.findtext("tstamps")).strip("/").split("/"):
            path.push_back(p.KIID(identifier))
        fp.SetPath(path)
        fp.SetDNP(comp.find('property[@name="dnp"]') is not None)
        if ref.startswith("TP"):
            fp.SetExcludedFromBOM(True)
            fp.SetExcludedFromPosFiles(True)
        board.Add(fp)
        fp.SetPosition(point(x, y))
        fp.SetOrientationDegrees(angle)
        for pad in fp.Pads():
            if pad.GetNumber():
                pad_net(ref, pad)
        if ref in ("TP20", "TP21"):
            fp.Flip(fp.GetPosition(), p.FLIP_DIRECTION_LEFT_RIGHT)
            pad = list(fp.Pads())[0]
            assert pad.GetSize() == point(1.5, 1.5)
            assert pad.GetLayerSet().Contains(p.B_Mask)
            assert not pad.GetLayerSet().Contains(p.B_Paste)
            add_native_pin_label(fp, comp.findtext("value"), point(x, y + 2.0))
        offset = {"J1": (0.8, 0), "U1": (0.4, -2.25), "C59": (0, 1.05),
                  "R60": (-1.5, 0), "R61": (-1.5, 0), "R63": (-1.55, 0),
                  "C60": (-1.55, 0), "D4": (0, 1.15),
                  "TP20": (0, -1.35), "TP21": (0, -1.35),
                  "TP22": (1.8, 0), "TP23": (-1.8, .8)}.get(ref, (0, -1.1))
        apply_native_fields(fp, point(x + offset[0], y + offset[1]))

    with TemporaryDirectory() as tmp:
        stage = Path(tmp) / "stage.kicad_pcb"
        p.SaveBoard(str(stage), board)
        written = {reference(b): b for _, _, b in objects(stage.read_text(encoding="utf-8"))
                   if b.startswith("(footprint ")}
    raw = source.read_bytes()
    original = raw.decode("utf-8")
    changed = []
    edges = 0
    for start, end, block in objects(original):
        if block.startswith("(footprint ") and reference(block) == "J2":
            changed.append((start, end, written["J2"]))
        elif block.startswith("(footprint ") and reference(block) == "U4":
            new = block
            for pin, gpio in [("39", "27"), ("40", "28")]:
                old, node = nets[("U4", pin)]
                new, count = re.subn(
                    rf'\(net "unconnected-\(U4-P0\.{gpio}-Pad{pin}\)"\)(\s+\(pinfunction "[^"]+"\)\s+)\(pintype "bidirectional\+no_connect"\)',
                    lambda m: f'(net "{old}"){m[1]}(pintype "{node.get("pintype")}")',
                    new,
                )
                assert count == 1, pin
            changed.append((start, end, new))
        elif block.startswith(("(gr_line", "(gr_arc")) and '(layer "Edge.Cuts")' in block:
            def extend(match):
                x = float(match[2])
                return f"{match[1]} {x+10:.6f}" if x >= 147 else match[0]
            new = re.sub(r'(\((?:start|mid|end)) ([\d.]+)', extend, block)
            if new != block:
                edges += 1
                changed.append((start, end, new))
        elif block.startswith('(gr_text "REV 1.2"'):
            changed.append((start, end, block.replace('"REV 1.2"', '"REV 1.3"', 1)))
    assert edges == 5 and len(changed) == 8, (edges, len(changed))
    for start, end, new in reversed(changed):
        original = original[:start] + new + original[end:]
    end = original.rfind(")")
    original = original[:end] + "".join("\t" + written[r] + "\n" for r in PLACES) + original[end:]
    target.write_bytes(original.encode("utf-8"))

    def preserved(data):
        return [b for _, _, b in objects(data) if
                b.startswith(("(segment ", "(arc ", "(via ", "(zone ", "(setup "))]

    assert preserved(raw.decode("utf-8")) == preserved(target.read_bytes().decode("utf-8"))
    candidate = p.LoadBoard(str(target))
    outline = p.SHAPE_POLY_SET()
    assert candidate.GetBoardPolygonOutlines(outline, False)
    assert outline.BBox().GetSize() == point(60, 25)
    assert len(board.GetTracks()) == len(candidate.GetTracks())
    print(f"60 x 25 mm; all {len(candidate.GetTracks())} saved route objects and all zones unchanged")


if __name__ == "__main__":
    update(*(Path(s).resolve() for s in sys.argv[1:]))

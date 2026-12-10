"""Patch the saved board; do not generate, place or route other items."""

from pathlib import Path
import re
import sys

import pcbnew as p

from organize_rev12 import outline, refs
from place_rev12 import coords, pt


SWITCH = "SW_Tactile_3.50x3.00mm_4Pad_Provisional"
H3_XY = (47.7, 16.25)
TOKENS = re.compile(r'"(?:[^"\\]|\\.)*"|[()]|[^\s()"]+')


def footprint_spans(source):
    depth = 0
    for match in TOKENS.finditer(source):
        token = match.group()
        if token == "(":
            if depth == 1:
                start = match.start()
            depth += 1
        elif token == ")":
            depth -= 1
            if depth == 1 and source.startswith("(footprint ",start):
                end = match.end()
                text = source[start:end]
                ref = re.search(r'\(property\s+"Reference"\s+"([^"]+)"',text).group(1)
                yield ref,start,end


def copy_field(a, b):
    b.SetText(a.GetText())
    b.SetLayer(a.GetLayer())
    b.SetPosition(a.GetPosition())
    b.SetTextAngle(a.GetTextAngle())
    b.SetTextSize(a.GetTextSize())
    b.SetTextThickness(a.GetTextThickness())
    b.SetVisible(a.IsVisible())
    b.SetMirrored(a.IsMirrored())
    b.SetKeepUpright(a.IsKeepUpright())


def main():
    source, output = (Path(s).resolve() for s in sys.argv[1:])
    from frozen_design import check_output_file
    check_output_file(output)
    board = p.LoadBoard(str(source))
    fs = refs(board)
    old = fs["SW1"]
    assert not list(old.Pads()) and not old.GetFPIDAsString()
    assert "H3" not in fs
    sw = p.FootprintLoad(str(source.parent/"WingRev1.pretty"),SWITCH)
    assert sw
    sw.SetFPIDAsString("WingRev1:"+SWITCH)
    sw.SetPosition(old.GetPosition())
    sw.SetOrientation(old.GetOrientation())
    sw.SetAttributes(old.GetAttributes() | p.FP_SMD)
    sw.SetReference("SW1")
    sw.SetValue(old.GetValue())
    sw.SetPath(old.GetPath())
    sw.SetUuid(old.m_Uuid)
    copy_field(old.Reference(),sw.Reference())
    copy_field(old.Value(),sw.Value())
    parent = old.GetParentGroup()
    if parent:
        parent.RemoveItem(old)
    board.Delete(old)
    board.Add(sw)
    if parent:
        parent.AddItem(sw)
    assert all(not pad.GetNetname() for pad in sw.Pads())

    h1 = fs["H1"]
    h3 = p.Cast_to_FOOTPRINT(h1.Duplicate(False))
    h3.FixUuids()
    h3.SetReference("H3")
    h3.SetPath(p.KIID_PATH())
    h3.SetAttributes(h3.GetAttributes() | p.FP_BOARD_ONLY | p.FP_EXCLUDE_FROM_BOM | p.FP_EXCLUDE_FROM_POS_FILES)
    h3.SetPosition(pt(*H3_XY))
    # Use only assembly-layer identification at the provisional mounting point.
    h3.Reference().SetVisible(False)
    board.Add(h3)
    a, = h1.Pads()
    b, = h3.Pads()
    assert a.GetDrillSize()==b.GetDrillSize() and b.GetAttribute()==p.PAD_ATTRIB_NPTH
    assert abs(p.ToMM(b.GetDrillSize().x)-2.2)<.001
    assert p.SaveBoard(str(output),board)
    # Keep the rest of the human board byte-for-byte, not a reserialization.
    base = source.read_bytes().decode("utf-8")
    generated = output.read_bytes().decode("utf-8")
    new = {n:generated[a:b] for n,a,b in footprint_spans(generated) if n in {"SW1","H3"}}
    a,b = next((a,b) for n,a,b in footprint_spans(base) if n=="SW1")
    end = base.rfind(")")
    updated = base[:a] + new["SW1"] + base[b:end] + "\t" + new["H3"] + "\n" + base[end:]
    restored = updated[:a] + base[a:b] + updated[a+len(new["SW1"]):]
    insert = end
    tail = "\t" + new["H3"] + "\n"
    assert restored[insert:insert+len(tail)] == tail
    assert restored[:insert] + restored[insert+len(tail):] == base
    output.write_bytes(updated.encode("utf-8"))
    persisted = p.LoadBoard(str(output))
    assert outline(persisted)==outline(board)
    after = refs(persisted)
    sw2 = after["SW1"]
    assert sw.GetPosition()==sw2.GetPosition()
    assert (sw.GetOrientationDegrees()-sw2.GetOrientationDegrees())%360==0
    assert sw.Reference().GetPosition()==sw2.Reference().GetPosition()
    assert set(pad.GetNumber() for pad in sw2.Pads())=={"A","B","C","D"}
    for pad in sw2.Pads():
        print(pad.GetNumber(),coords(pad.GetPosition()),pad.GetNetname())
    print("H3",coords(after["H3"].GetPosition()),"2.2 mm non-plated")


if __name__=="__main__":
    main()

"""Replace only J1 and J2 in a saved PCB copy."""
from pathlib import Path
import argparse
from tempfile import TemporaryDirectory
import xml.etree.ElementTree as ET
from zipfile import ZipFile

import pcbnew as p

from add_sw1_h3 import footprint_spans
from extend_rev13_pcb import objects, point
from footprint_standard import apply_native_fields

BASE = Path(__file__).resolve().parent
LIB = "USB_C_16P_Stock_Valcon_Based"


def footprints(text):
    return {ref: (a, b, text[a:b]) for ref, a, b in footprint_spans(text)}


def patch_pcb(root, preserve_position=False):
    from frozen_design import check_output_directory
    check_output_directory(root)
    old = root / "Wing_Rev1.kicad_pcb"
    initial = old.read_bytes().decode("utf-8")
    blocks = footprints(initial)
    _, _, restore_j2 = footprints(ZipFile(BASE / "Rev1.2_Pre_Rev1.3.zip")
                                  .read(old.name).decode("utf-8"))["J2"]
    board = p.LoadBoard(str(old))
    j1 = board.FindFootprintByReference("J1")
    assert j1 and j1.GetFPID().GetLibItemName() == "USB_C_16P_Placement_Reserve"
    assert j1.GetOrientationDegrees() == 90 and not j1.IsFlipped()
    assert preserve_position or j1.GetPosition() in (
        point(155.9, 106.9), point(169.825, 104.075), point(167.075, 104.875)
    ), (
        "Check the current J1 placement before preparing a review candidate."
    )
    j2 = board.FindFootprintByReference("J2")
    if not preserve_position:
        assert j2.GetPosition() in (point(155, 116.5), point(145.05, 120.375))
    new = p.FootprintLoad(str(root / "WingRev1.pretty"), LIB)
    new.SetFPID(p.LIB_ID("WingRev1", LIB))
    new.SetReference("J1")
    new.SetPath(j1.GetPath())
    original_id = j1.m_Uuid.AsString()
    new.SetDNP(True)
    board.Remove(j1)
    board.Add(new)
    new.SetOrientationDegrees(90)
    new.SetPosition(j1.GetPosition() if preserve_position else point(156.815, 106.9))
    apply_native_fields(new)

    netlist = ET.parse(root / "connector.net.xml")
    new.SetValue(netlist.find('./components/comp[@ref="J1"]/value').text)
    expected = {x.get("pin"): (n.get("name"), x) for n in netlist.findall("./nets/net")
                for x in n if x.get("ref") == "J1"}
    for pad in new.Pads():
        key = pad.GetNumber()
        if not key:
            continue
        name, pin = expected[key]
        net = board.FindNet(name)
        if not net:
            net = p.NETINFO_ITEM(board, name)
            board.Add(net)
        pad.SetNet(net)
        pad.SetPinType(pin.get("pintype", ""))
        pad.SetPinFunction(pin.get("pinfunction", ""))
    with TemporaryDirectory() as t:
        native = Path(t) / old.name
        assert p.SaveBoard(str(native), board)
        _, _, replace_j1 = footprints(native.read_bytes().decode("utf-8"))["J1"]
        replace_j1 = replace_j1.replace(new.m_Uuid.AsString(), original_id, 1)
    replacements = {"J1": replace_j1}
    if not preserve_position:
        replacements["J2"] = restore_j2
    spans = [(blocks[r][0], blocks[r][1], fp) for r, fp in replacements.items()]
    result = initial
    for a, b, fp in sorted(spans, reverse=True):
        result = result[:a] + fp + result[b:]
    def unaffected(text):
        skip = {footprints(text)[ref][2] for ref in replacements}
        return [x for _, _, x in objects(text) if x not in skip]
    assert unaffected(initial) == unaffected(result)
    old.write_bytes(result.encode("utf-8"))
    verified = p.LoadBoard(str(old))
    assert verified.FindFootprintByReference("J2").GetPosition() == point(145.05, 120.375)
    return expected


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("project", type=Path)
    parser.add_argument("--preserve-position", action="store_true",
                        help="Replace J1 at its saved position and leave J2 untouched.")
    args = parser.parse_args()
    patch_pcb(args.project.resolve(), args.preserve_position)

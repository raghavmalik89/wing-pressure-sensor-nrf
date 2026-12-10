"""Build the unrouted Rev 1.2 board with KiCad's bundled Python."""

from itertools import combinations
from math import hypot, sqrt
from pathlib import Path
from xml.etree import ElementTree as ET
from xml.sax.saxutils import escape

import pcbnew as p

HERE = Path(__file__).resolve().parent
LIB = Path(p.__file__).resolve().parents[3] / "share/kicad/footprints"
ORIGIN = 100
WIDTH, HEIGHT, RADIUS = 50, 25, 3
THICKNESS = 0.8
J3_INSET = 1.8
RF = (0, 0, 6.5, 6.5)
BAT = (17, 1.5, 52, 23.5)
JAWS = (28.5, 0, 46.2, 5.2)
CABLE = (35.6, 13.25, 43.1, 25)
BODIES = {"SW1": (4, 3)}
BOTTOM_TEST = {"TP10", "TP11"}
BOTTOM = BOTTOM_TEST | {"J3"}
PCB_FOOTPRINT = {"U5": "WingRev1:Bosch_BMP581_2x2mm"}
POS = {
    "AE1": (2.5, 4.2, 90), "L5": (7.63, 5.45, 180),
    "C41": (10.1, 5.9, 180), "R30": (12.55, 6.35, 180),
    "L3": (15.76, 7.2, 180), "L4": (8.55, 7.75, 270),
    "TP17": (11.37, 8.27, 0), "U4": (20.88, 7.4, 180),
    "C40": (16.36, 8.74, 270), "C34": (16.15, 10.27, 180),
    "Y1": (14.55, 12.3, 180), "C36": (13.15, 10.05, 0),
    "C37": (14.28, 14.32, 180), "C31": (16.85, 12.52, 270),
    "C30": (23.07, 2.5, 90), "C33": (25.8, 9.55, 0),
    "L1": (22.88, 12.72, 270), "L2": (20.89, 12.35, 90),
    "C35": (19.24, 14.4, 0), "C32": (25.62, 11.96, 0),
    "Y2": (26.85, 6.55, 180), "C38": (28.17, 8.62, 0),
    "C39": (28.31, 10.65, 0),
    "U5": (26.6, 22.62, 0), "C50": (26.9, 19.82, 0),
    "C51": (23.3, 22.43, 180), "R52": (23.73, 19.14, 90),
    "R54": (21.88, 19.1, 90), "U6": (31.28, 14.2, 0),
    "R50": (24.65, 16.15, 0), "R51": (28.0, 16.15, 0),
    "C52": (31.0, 11.29, 0), "C53": (33.45, 17.2, 0),
    "C54": (34.0, 13.0, 90), "SW1": (34.35, 8.1, 0),
    "D3": (38.8, 7.28, 0), "R53": (38.3, 9.85, 90),
    "J2": (46.3, 16.5, 270), "JP2": (45.4, 12.55, 0),
    "U2": (45.35, 9.7, 0), "C3": (47.65, 6.5, 0),
    "C4": (41.48, 10.72, 180), "R9": (44.88, 20.8, 0),
    "R10": (48.1, 20.8, 0), "J3": (43.7, J3_INSET, 0),
    "H1": (14.5, 3, 0), "H2": (14.5, 22, 0),
    "TP6": (36.2, 11.9, 0), "TP7": (48.5, 10.7, 0),
    "TP8": (41.58, 7.15, 0), "TP10": (48.0, 9.1, 0),
    "TP11": (48.0, 12.2, 0), "TP12": (30.55, 6.48, 0),
    "TP13": (33.46, 20.0, 0),
}


def pt(x, y):
    return p.VECTOR2I(p.FromMM(ORIGIN + x), p.FromMM(ORIGIN + y))


def coords(v):
    return p.ToMM(v.x) - ORIGIN, p.ToMM(v.y) - ORIGIN


def mark(parent, layer, points):
    for a, b in zip(points, points[1:]):
        line = p.PCB_SHAPE(parent)
        line.SetShape(p.SHAPE_T_SEGMENT)
        line.SetStart(pt(*a))
        line.SetEnd(pt(*b))
        line.SetWidth(p.FromMM(0.1))
        line.SetLayer(layer)
        parent.Add(line)


def rectangle(parent, layer, box):
    x, y, xx, yy = box
    mark(parent, layer, [(x, y), (xx, y), (xx, yy), (x, yy), (x, y)])


def label(board, layer, s, x, y, size=0.8):
    item = p.PCB_TEXT(board)
    item.SetText(s)
    item.SetPosition(pt(x, y))
    item.SetLayer(layer)
    item.SetTextSize(p.VECTOR2I(p.FromMM(size), p.FromMM(size)))
    item.SetTextThickness(p.FromMM(0.12))
    item.SetMirrored(layer == p.B_SilkS)
    board.Add(item)
    return item


def geometry(board):
    r, w, h = RADIUS, WIDTH, HEIGHT
    d = r / sqrt(2)
    for a, b in [
        ((r, 0), (w-r, 0)), ((w, r), (w, h-r)),
        ((w-r, h), (r, h)), ((0, h-r), (0, r)),
    ]:
        mark(board, p.Edge_Cuts, [a, b])
    for a, m, b in [
        ((w-r, 0), (w-r+d, r-d), (w, r)),
        ((w, h-r), (w-r+d, h-r+d), (w-r, h)),
        ((r, h), (r-d, h-r+d), (0, h-r)),
        ((0, r), (r-d, r-d), (r, 0)),
    ]:
        arc = p.PCB_SHAPE(board)
        arc.SetShape(p.SHAPE_T_ARC)
        arc.SetArcGeometry(pt(*a), pt(*m), pt(*b))
        arc.SetWidth(p.FromMM(0.1))
        arc.SetLayer(p.Edge_Cuts)
        board.Add(arc)
    x, y, xx, yy = RF
    for layers, tracks, name in [
        ((p.F_Cu,), False, "AE1: no fill or vias; feed path only"),
        ((p.In1_Cu, p.In2_Cu, p.B_Cu), True, "AE1: no tracks, vias or fill below L1"),
    ]:
        layer_set = p.LSET()
        for layer in layers:
            layer_set.addLayer(layer)
        zone = p.ZONE(board)
        zone.SetZoneName(name)
        zone.SetIsRuleArea(True)
        zone.SetLayerSet(layer_set)
        zone.SetDoNotAllowZoneFills(True)
        zone.SetDoNotAllowVias(True)
        zone.SetDoNotAllowTracks(tracks)
        zone.SetDoNotAllowPads(tracks)
        zone.SetDoNotAllowFootprints(False)
        outline = zone.Outline()
        outline.NewOutline()
        for xy in [(x, y), (xx, y), (xx, yy), (x, yy)]:
            xy = pt(*xy)
            outline.Append(xy.x, xy.y)
        board.Add(zone)
    rectangle(board, p.Dwgs_User, BAT)
    rectangle(board, p.Cmts_User, JAWS)
    rectangle(board, p.Cmts_User, CABLE)
    label(board, p.Cmts_User, "J2 PLUG AND CABLE RESERVE", 39.35, 27)
    mark(board, p.Dwgs_User, [(12, 0), (12, HEIGHT)])
    label(board, p.Dwgs_User, "NO PACK OR HARDWARE IN NOSE", 9, 27)
    label(board, p.Dwgs_User, "602030 PACK BELOW PCB", 36, 27)
    label(board, p.Cmts_User, "J3 JAW RESERVE BOTH SIDES - PROVISIONAL", 33, -2)
    label(board, p.F_SilkS, "REV 1.2", 9, 17.1, 1)
    label(board, p.F_SilkS, "SN: __________", 9, 19.2)
    label(board, p.F_SilkS, "J2 +", 47.8, 19.92)
    label(board, p.Dwgs_User, "4 LAYERS / 0.8 mm / ENIG / PLACEMENT ONLY", 32, -4)


def make_footprint(board, comp):
    ref = comp.get("ref")
    x, y, angle = POS[ref]
    lib_id = PCB_FOOTPRINT.get(ref, comp.findtext("footprint"))
    if ref in BODIES:
        assert not lib_id, ref
        fp = p.FOOTPRINT(board)
        fp.SetAttributes(p.FP_EXCLUDE_FROM_POS_FILES)
        w, h = BODIES[ref]
        rectangle(fp, p.F_Fab, (x-w/2, y-h/2, x+w/2, y+h/2))
        rectangle(fp, p.F_CrtYd, (x-w/2-0.4, y-h/2-0.4, x+w/2+0.4, y+h/2+0.4))
        fp.SetPosition(pt(x, y))
        for item in fp.GraphicalItems():
            item.Move(p.VECTOR2I(-pt(x, y).x, -pt(x, y).y))
    else:
        library, name = lib_id.split(":", 1)
        folder = (HERE if library == "WingRev1" else LIB) / (library + ".pretty")
        fp = p.FootprintLoad(str(folder), name)
        if not fp:
            raise ValueError(f"{ref}: footprint not found: {folder / name}")
        fp.SetFPIDAsString(lib_id)
        fp.SetPosition(pt(x, y))
        fp.SetOrientationDegrees(angle)
    board.Add(fp)
    if ref in BOTTOM:
        fp.Flip(fp.GetPosition(), p.FLIP_DIRECTION_LEFT_RIGHT)
    fp.SetReference(ref)
    fp.SetValue(comp.findtext("value"))
    props = {n.get("name") for n in comp.findall("property")}
    attrs = fp.GetAttributes()
    for key, flag in [
        ("dnp", p.FP_DNP), ("exclude_from_bom", p.FP_EXCLUDE_FROM_BOM),
        ("exclude_from_pos_files", p.FP_EXCLUDE_FROM_POS_FILES),
    ]:
        if key in props:
            attrs |= flag
    fp.SetAttributes(attrs)
    path = p.KIID_PATH()
    for uid in comp.find("sheetpath").get("tstamps").strip("/").split("/") + [comp.findtext("tstamps")]:
        if uid:
            path.push_back(p.KIID(uid))
    fp.SetPath(path)
    from footprint_standard import apply_native_fields
    apply_native_fields(fp)
    return fp


def bounds(fp):
    layer = p.B_CrtYd if fp.IsFlipped() else p.F_CrtYd
    items = [g for g in fp.GraphicalItems() if g.GetLayer() == layer]
    items = items or list(fp.Pads())
    boxes = [item.GetBoundingBox() for item in items]
    a, b = [coords(box.GetOrigin()) for box in boxes], [coords(box.GetEnd()) for box in boxes]
    return min(q[0] for q in a), min(q[1] for q in a), max(q[0] for q in b), max(q[1] for q in b)


def overlap(a, b):
    return min(a[2], b[2]) > max(a[0], b[0]) and min(a[3], b[3]) > max(a[1], b[1])


def gap(a, b):
    return hypot(max(b[0]-a[2], a[0]-b[2], 0), max(b[1]-a[3], a[1]-b[3], 0))


def in_board(x, y):
    cx = max(RADIUS, min(WIDTH-RADIUS, x))
    cy = max(RADIUS, min(HEIGHT-RADIUS, y))
    return hypot(x-cx, y-cy) <= RADIUS


def item_bounds(item):
    b = item.GetBoundingBox()
    return (*coords(b.GetOrigin()), *coords(b.GetEnd()))


def check(board, fps, box, expected):
    top = {ref: b for ref, b in box.items() if ref not in BOTTOM}
    conflicts = []
    for ref, b in top.items():
        if not all(in_board(x, y) for x in (b[0], b[2]) for y in (b[1], b[3])):
            conflicts.append(("EDGE", ref, b))
        if overlap(b, JAWS):
            conflicts.append(("JAW", ref, b))
        if ref != "J2" and overlap(b, CABLE):
            conflicts.append(("CABLE", ref, b))
        if ref != "AE1" and overlap(b, RF):
            conflicts.append(("RF", ref, b))
    for (ref, a), (other, b) in combinations(top.items(), 2):
        if overlap(a, b):
            conflicts.append(("OVERLAP", ref, other, a, b))
        elif gap(a, b) < 0.21:
            print("TIGHT", ref, other, round(gap(a, b), 3))
    assert not conflicts, conflicts
    actual = {(fp.GetReference(), pad.GetNumber()): pad.GetNetname()
              for fp in fps.values() for pad in fp.Pads()}
    missing = [(ref, pin) for (ref, pin) in expected if (ref, pin) not in actual]
    assert {ref for ref, pin in missing} == set(BODIES), missing
    assert all(actual[key] == net for key, net in expected.items() if key in actual)
    assert set(actual) - set(expected) <= {("H1", ""), ("H2", ""), ("U4", "")}, set(actual) - set(expected)
    assert not list(board.GetTracks())
    outline = [shape for shape in board.GetDrawings() if shape.GetLayer() == p.Edge_Cuts]
    assert sum(shape.GetShape() == p.SHAPE_T_ARC for shape in outline) == 4
    assert sum(shape.GetShape() == p.SHAPE_T_SEGMENT for shape in outline) == 4
    assert {fp.GetReference() for fp in fps.values() if fp.IsFlipped()} == BOTTOM
    assert all(not overlap(box[ref], JAWS) and not overlap(box[ref], RF) for ref in BOTTOM_TEST)
    u5 = fps["U5"]
    u5_pads = {pad.GetNumber(): pad.GetPosition() for pad in u5.Pads()}
    assert len(u5_pads) == 10 and u5_pads["1"].x < u5.GetPosition().x
    assert u5_pads["10"].x < u5_pads["8"].x and u5_pads["3"].x < u5_pads["5"].x
    assert u5_pads["1"].y < u5_pads["2"].y and u5_pads["7"].y < u5_pads["6"].y
    for ref in BOTTOM_TEST:
        pad, = fps[ref].Pads()
        assert pad.GetLayerSet().Contains(p.B_Cu)
        assert not pad.GetLayerSet().Contains(p.B_Paste)
    assert {fp.GetReference() for fp in fps.values() if fp.GetAttributes() & p.FP_DNP} == {"Y2", "C38", "C39"}
    for ref in ("H1", "H2"):
        hole, = fps[ref].Pads()
        assert abs(p.ToMM(hole.GetDrillSize().x) - 2.2) < 0.001
        assert hole.GetAttribute() == p.PAD_ATTRIB_NPTH
    pads = sorted(fps["J3"].Pads(), key=lambda pad: int(pad.GetNumber()))
    order = [pad.GetNetname() for pad in pads]
    assert order == ["VDD", "GND", "SWDIO", "SWCLK", "nRESET", "GND"], order
    for i, pad in enumerate(pads):
        layers = pad.GetLayerSet()
        assert layers.Contains(p.B_Cu) and layers.Contains(p.B_Mask) and not layers.Contains(p.B_Paste)
        x, y = coords(pad.GetPosition())
        assert abs(x-(43.7-2.54*i)) < 0.001 and abs(y-J3_INSET) < 0.001, (i, x, y)
        assert abs(p.ToMM(pad.GetSize().x)-1.5) < 0.001 and abs(p.ToMM(pad.GetSize().y)-2.5) < 0.001
    print(f"{len(fps)} footprints/envelopes, {len(expected)-len(missing)} netlist pad mappings, "
          f"{len(missing)} deferred mappings, no tracks or vias")
    for ref in ("AE1", "U4", "L3", "R30", "L1", "L2", "Y1", "U2", "D3", "J2", "J3"):
        print(ref, ", ".join(f"{pad.GetNumber()}: {tuple(round(x, 2) for x in coords(pad.GetPosition()))}"
                             for pad in fps[ref].Pads() if ref != "U4" or pad.GetNumber() in
                             {"1", "13", "30", "31", "33", "34", "35", "36", "46", "47", "48"}))


def diagram(path, box, bottom=False, assembly=False, grouped=False):
    scale = 21.6

    def px(x):
        return round((x+4)*scale, 2)

    def py(y):
        return round((y+6)*scale, 2)

    def mirror(x):
        return WIDTH-x if bottom else x

    def rect(b, fill, stroke, dash=""):
        x, y, xx, yy = b
        dash = f' stroke-dasharray="{dash}"' if dash else ""
        return (f'<rect x="{px(min(mirror(x),mirror(xx)))}" y="{py(y)}" '
                f'width="{(xx-x)*scale:.2f}" height="{(yy-y)*scale:.2f}" '
                f'fill="{fill}" stroke="{stroke}" stroke-width="1.9"{dash}/>')

    def lines(s, x, y, size=0.65, color="#edf3f2"):
        return (f'<text x="{px(x)}" y="{py(y+size*.34)}" fill="{color}" font-size="{round(size*scale)}" '
                f'text-anchor="middle">{escape(s)}</text>')

    side = "BOTTOM / VIEW FROM BATTERY SIDE" if bottom else (
        "TOP-SIDE ASSEMBLY DRAWING" if assembly else "TOP / COMPONENT SIDE")
    if grouped:
        from organize_rev12 import GROUPS
        side = "TOP / FUNCTIONAL BLOCK PLACEMENT"
        colors = {ref: color for refs, color in GROUPS.values() for ref in refs.split()}
    svg = [
        '<svg xmlns="http://www.w3.org/2000/svg" width="1296" height="864" viewBox="0 0 1296 864">',
        '<g font-family="Arial, sans-serif">',
        '<rect width="1296" height="864" fill="#121b21"/>',
        lines("WING PRESSURE SENSOR   /   REV 1.2", 25, -4.2, 1.35),
        lines(side + "  |  PRELIMINARY  |  50 x 25 mm  |  NO ROUTING", 25, -2.15, 0.93),
        '<defs><clipPath id="board"><rect x="86.4" y="129.6" width="1080" height="540" rx="64.8"/></clipPath></defs>',
        '<rect x="86.4" y="129.6" width="1080" height="540" rx="64.8" fill="#165043" stroke="#a3d0ba" stroke-width="3.2"/>',
        rect(JAWS, "none", "#81bbff", "8 5"),
        '<g clip-path="url(#board)">' + rect(RF, "#543828", "#f3b46e", "8 5") + "</g>",
        f'<line x1="{px(mirror(12))}" x2="{px(mirror(12))}" y1="{py(0)}" y2="{py(25)}" stroke="#daaa6d" '
        'stroke-width="2.1" stroke-dasharray="9 7"/>',
    ]
    for ref in ("H1", "H2"):
        x, y, _ = POS[ref]
        svg.extend([
            f'<circle cx="{px(mirror(x))}" cy="{py(y)}" r="47.52" fill="none" stroke="#b7c9c2" stroke-width="1.9"/>',
            f'<circle cx="{px(mirror(x))}" cy="{py(y)}" r="23.76" fill="#121b21"/>',
            lines(ref, mirror(x), y, .60),
        ])
    if bottom:
        svg.append(rect(BAT, "#35576a", "#a2d6ff", "9 6"))
        svg.append(rect(JAWS, "none", "#81bbff", "8 5"))
        svg.append(lines("PACK ENVELOPE  35 x 22 x 7.5 mm", mirror(34.5), 12.1, .92))
        svg.append(lines("Remove pack for clip access", mirror(34.5), 14.0, .73))
        for i, signal in enumerate(("VTref", "GND", "SWDIO", "SWCLK", "nRESET", "GND")):
            x = 43.7 - 2.54*i
            svg.append(rect((x-.75, J3_INSET-1.25, x+.75, J3_INSET+1.25), "#ebc380", "#fff0c1"))
            svg.append(lines(str(i+1), mirror(x), J3_INSET, .75, "#202018"))
            svg.append(lines(signal, mirror(x), 4.1, .51))
        for ref in sorted(BOTTOM_TEST):
            x, y, _ = POS[ref]
            svg.append(f'<circle cx="{px(mirror(x))}" cy="{py(y)}" r="10.8" fill="#ebc380"/>')
            svg.append(lines(ref, mirror(x)+2.0, y, .65))
    else:
        svg.append(rect(CABLE, "#2e5260", "#9dcbe2", "6 4"))
        svg.append(lines("PLUG / LEAD", 39.35, 15.2, .60))
        svg.append(lines("TO EDGE", 39.35, 23.3, .60))
        for ref, b in sorted(box.items()):
            if ref in {"H1", "H2"} | BOTTOM:
                continue
            placeholder = ref in BODIES
            dnp = ref in {"Y2", "C38", "C39"}
            fill = colors.get(ref, "#252f33") if grouped else (
                "#394643" if dnp else "#694b30" if placeholder else "#252f33")
            svg.append(rect(b, fill,
                            "#a4a99d" if dnp else "#ffc78a" if placeholder else "#c3d9da",
                            "5 3" if (placeholder or dnp) else ""))
            svg.append(lines(ref, (b[0]+b[2])/2, (b[1]+b[3])/2, .61))
        for ref, dx, dy in [("J2", 2, -.5), ("U5", -.7625, -.25),
                            ("U4", 2.95, 2.2), ("D3", -.79, 0)]:
            x, y, _ = POS[ref]
            svg.append(f'<circle cx="{px(x+dx)}" cy="{py(y+dy)}" r="3.2" fill="#f8d77e"/>')
        svg.append(lines("PRESSURE INLET", POS["U5"][0], 25.8, .65, "#b6deee"))
    if grouped:
        for i, (name, (_, color)) in enumerate(GROUPS.items()):
            col, row = i % 4, i // 4
            x, y = 1 + col*13, 27.55 + row*1.38
            svg.append(rect((x-.85, y-.37, x, y+.37), color, "#a4a99d"))
            svg.append(f'<text x="{px(x+.35)}" y="{py(y+.22)}" fill="#edf3f2" font-size="13">{escape(name)}</text>')
        svg.append(lines("J3, TP10 and TP11 are on the bottom. Dashed bodies: SW1 reserve and DNP clock.", 25, 32.7, .65))
        svg.append("</g></svg>")
        path.write_text("\n".join(svg)+"\n",encoding="ascii")
        return
    svg += [
        lines("Orange: antenna copper rule area and 12 mm nose exclusion   |   Blue: provisional clip jaw reserve", 25, 28, .69),
        lines("Pack box is a bottom projection; remove the pack before attaching the clip" if bottom
              else "Dashed: SW1 (no lands); Y2, C38 and C39 (not fitted). Dots: pin 1 or LED cathode.", 25, 29.5, .69),
        lines("PLACEMENT REVIEW ONLY  /  NOT FOR FABRICATION", 25, 32, .86, "#b7c9c2"), "</g></svg>",
    ]
    path.write_text("\n".join(svg) + "\n", encoding="ascii")


def main():
    from frozen_design import check_output_directory
    check_output_directory(HERE)
    source = ET.parse(HERE / "Rev1.2.net.xml").getroot()
    board = p.BOARD()
    board.SetCopperLayerCount(4)
    board.GetDesignSettings().SetBoardThickness(p.FromMM(THICKNESS))
    title = board.GetTitleBlock()
    title.SetTitle("Wing Pressure Sensor - Preliminary placement only")
    title.SetRevision("1.2")
    board.SetTitleBlock(title)
    geometry(board)
    fps = {}
    for comp in source.findall("components/comp"):
        ref = comp.get("ref")
        if not ref.startswith("FLG") and not ref.startswith("#"):
            fps[ref] = make_footprint(board, comp)
    assert set(fps) == set(POS), set(fps) ^ set(POS)
    expected = {}
    for net in source.findall("nets/net"):
        name = net.get("name")
        if name.startswith("unconnected-"):
            # The XML export displays pin-name slashes; KiCad stores them escaped.
            name = name.replace("/", "{slash}")
        nodes = [node for node in net.findall("node") if node.get("ref") in fps]
        if not nodes:
            continue
        info = p.NETINFO_ITEM(board, name)
        board.Add(info)
        for node in nodes:
            ref, pin = node.get("ref"), node.get("pin")
            expected[ref, pin] = name
            for pad in fps[ref].Pads():
                if pad.GetNumber() == pin:
                    pad.SetNet(info)
    box = {ref: bounds(fp) for ref, fp in fps.items()}
    check(board, fps, box, expected)
    from organize_rev12 import legend, add_groups
    legend(board, fps)
    add_groups(board, fps)
    for ref, fp in fps.items():
        if not list(fp.Models()) and ref not in BODIES and ref not in {"H1", "H2", "J3"}:
            print("NO MODEL", ref)
    p.SaveBoard(str(HERE / "Wing_Rev1.kicad_pcb"), board)
    for side in ("top", "bottom"):
        diagram(HERE / f"Rev1.2_Placement_{side}.svg", box, bottom=side == "bottom")
    diagram(HERE / "Rev1.2_Assembly_top.svg", box, assembly=True)


if __name__ == "__main__":
    main()

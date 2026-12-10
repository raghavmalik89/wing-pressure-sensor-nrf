"""Organise existing footprints without rebuilding the PCB or the nets."""

from pathlib import Path
import sys

import pcbnew as p

GROUPS = {
    "01 MCU and RF": ("U4 AE1 L3 L4 L5 C40 C41 R30 TP17", "#755236"),
    "02 MCU supply and DC-DC": ("C30 C31 C32 C33 C34 C35 L1 L2", "#385775"),
    "03 32 MHz clock": ("Y1 C36 C37", "#653e64"),
    "04 32.768 kHz clock DNP": ("Y2 C38 C39", "#483e65"),
    "05 Pressure": ("U5 R52 R54 C50 C51", "#465d35"),
    "06 Accelerometer": ("U6 C52 C53 C54", "#37645e"),
    "07 Battery and regulator": ("J2 JP2 U2 C3 C4 TP6 TP7 TP8", "#70404a"),
    "08 Battery ADC divider": ("R9 R10", "#754942"),
    "09 I2C and sensor test": ("R50 R51 TP10 TP11 TP12 TP13", "#455784"),
    "10 User interface": ("SW1 D3 R53", "#645831"),
    "11 SWD bottom": ("J3", "#35576a"),
}


def refs(board):
    return {f.GetReference(): f for f in board.GetFootprints()}


def native_text(fp, value, layer, xy, size, stroke):
    item = p.PCB_TEXT(fp)
    item.SetText(value)
    item.SetLayer(layer)
    item.SetPosition(xy)
    item.SetTextSize(p.VECTOR2I(p.FromMM(size), p.FromMM(size)))
    item.SetTextThickness(p.FromMM(stroke))
    item.SetKeepUpright(True)
    item.SetMirrored(fp.IsFlipped())
    fp.Add(item)
    return item


def legend(board, footprints):
    from place_rev12 import JAWS, CABLE, RF, bounds, in_board, item_bounds, gap, coords, pt

    old = {}
    for item in list(board.GetDrawings()):
        if not isinstance(item, p.PCB_TEXT):
            continue
        name, layer = item.GetText(), item.GetLayer()
        if name in footprints and layer in (p.F_SilkS, p.B_SilkS, p.Dwgs_User):
            if layer != p.Dwgs_User:
                old[name] = item.GetPosition()
            board.Delete(item)
        elif name == "J2 +" and layer == p.F_SilkS:
            old["J2"] = item.GetPosition()
            native_text(footprints["J2"], "+", layer, pt(49.05, 19.52), 1, .15)
            board.Delete(item)
        elif name.isdigit() and layer == p.B_SilkS and 1 <= int(name) <= 6:
            j3 = footprints["J3"]
            if not any(isinstance(g, p.PCB_TEXT) and g.GetText() == name for g in j3.GraphicalItems()):
                native_text(j3, name, layer, item.GetPosition(), 1, .15)
            board.Delete(item)
        elif name.startswith(("REV ", "SN:")) and layer == p.F_SilkS:
            item.SetTextSize(p.VECTOR2I(p.FromMM(1), p.FromMM(1)))
            item.SetTextThickness(p.FromMM(.15))

    for name, fp in footprints.items():
        silk, fab = (p.B_SilkS, p.B_Fab) if fp.IsFlipped() else (p.F_SilkS, p.F_Fab)
        field = fp.Reference()
        if field.IsVisible() and name not in old:
            old[name] = field.GetPosition()
        field.SetLayer(silk)
        field.SetTextAngle(p.EDA_ANGLE(0, p.DEGREES_T))
        field.SetMirrored(fp.IsFlipped())
        field.SetKeepUpright(True)
        field.SetTextSize(p.VECTOR2I(p.FromMM(1), p.FromMM(1)))
        field.SetTextThickness(p.FromMM(.15))
        field.SetVisible(False)
        fab_mark = None
        for g in list(fp.GraphicalItems()):
            if not isinstance(g, p.PCB_TEXT) or g.GetText() not in (name, "${REFERENCE}", "${REF}"):
                continue
            if fab_mark is None and g.GetLayer() == fab:
                fab_mark = g
            else:
                fp.Delete(g)
        if fab_mark is None:
            where = fp.GetPosition()
            if name == "J3":
                xs = [pad.GetPosition().x for pad in fp.Pads()]
                where = p.VECTOR2I((min(xs)+max(xs))//2,where.y)
            native_text(fp, "${REFERENCE}", fab, where, .8, .12)

    for flipped in (False, True):
        silk = p.B_SilkS if flipped else p.F_SilkS
        side = {name: fp for name, fp in footprints.items() if fp.IsFlipped() == flipped}
        boxes = {name: bounds(fp) for name, fp in side.items()}
        occupied = list(boxes.values()) + [JAWS]
        if not flipped:
            occupied += [CABLE, RF]
        occupied += [item_bounds(g) for fp in side.values() for g in fp.GraphicalItems()
                     if g.GetLayer() == silk]
        occupied += [item_bounds(g) for g in board.GetDrawings() if g.GetLayer() == silk]
        for name in sorted(side, key=lambda k: (k not in old, k)):
            f = side[name].Reference()
            a, b, c, d = boxes[name]
            x, y = (a+c)/2, (b+d)/2
            candidates = [coords(old[name])] if name in old else []
            candidates += [(cx, cy) for z in (1, 1.3, 1.65, 2)
                           for cx, cy in ((x,b-z), (x,d+z), (a-.06,b-z), (c+.06,d+z))]
            candidates += [(cx,y) for z in (1.5, 2, 2.5) for cx in (a-z,c+z)]
            f.SetPosition(pt(x,y))
            for cx, cy in candidates:
                f.SetPosition(pt(cx,cy))
                area = item_bounds(f)
                if (all(in_board(xx,yy) for xx in (area[0]-.3,area[2]+.3)
                        for yy in (area[1]-.3,area[3]+.3))
                    and all(gap(area, other) >= .17 for other in occupied)):
                    f.SetVisible(True)
                    occupied.append(area)
                    break


def add_groups(board, footprints):
    assigned = set()
    existing = {g.GetName(): g for g in board.Groups()}
    for name, (members, _) in GROUPS.items():
        group = existing.get(name)
        if group is None:
            group = p.PCB_GROUP(board)
            group.SetName(name)
            board.Add(group)
        for ref in members.split():
            fp = footprints[ref]
            if fp.GetParentGroup() not in (None, group):
                raise ValueError(f"{ref} already belongs to a different group")
            group.AddItem(fp)
            assert ref not in assigned
            assigned.add(ref)
    assert assigned == footprints.keys()-{"H1","H2"}


def electrical(board):
    return {f.GetReference(): (f.GetFPIDAsString(), f.GetValue(), f.GetLayer(),
                               f.GetAttributes(),
                               sorted((a.GetNumber(), a.GetNetname(), a.GetAttribute(),
                                       a.GetSize().x, a.GetSize().y,
                                       a.GetDrillSize().x, a.GetDrillSize().y)
                                      for a in f.Pads()))
            for f in board.GetFootprints()}


def outline(board):
    return sorted((str(d.GetShapeStr()),str(d.GetStart()),str(d.GetEnd()),
                   str(d.GetArcMid()) if d.GetShape() == p.SHAPE_T_ARC else "")
                  for d in board.GetDrawings() if d.GetLayer() == p.Edge_Cuts)


def verify_transforms(board):
    for fp in board.GetFootprints():
        elements = [fp.Reference(), fp.Value(), *fp.Pads(), *fp.GraphicalItems()]
        old = [i.GetPosition() for i in elements]
        offset = p.VECTOR2I(731000, 479000)
        fp.Move(offset)
        assert all(i.GetPosition() == k+offset for i,k in zip(elements,old)), fp.GetReference()
        fp.Move(-offset)
        assert all(i.GetPosition() == k for i,k in zip(elements,old)), fp.GetReference()
    for group in board.Groups():
        members = list(group.GetItems())
        offset = p.VECTOR2I(211000, -137000)
        prior = {f.GetReference(): f.GetPosition() for f in members}
        group.Move(offset)
        assert all(f.GetPosition() == prior[f.GetReference()]+offset for f in members)
        group.Move(-offset)
    # Work on a scratch board loaded from disk; do not save these transforms.
    for name in ("U4", "J2", "J3"):
        fp = refs(board)[name]
        anchor = fp.GetPosition()
        items = [fp.Reference(), *fp.Pads(),
                 *fp.GraphicalItems()]
        prior = [i.GetPosition() for i in items]
        fp.Rotate(anchor,p.EDA_ANGLE(90,p.DEGREES_T))
        for q,i in zip(prior,items):
            dx,dy = (q-anchor).x,(q-anchor).y
            assert i.GetPosition() == anchor+p.VECTOR2I(dy,-dx), name
        fp.Rotate(anchor,p.EDA_ANGLE(-90,p.DEGREES_T))
        fp.Flip(anchor,p.FLIP_DIRECTION_LEFT_RIGHT)
        for q,i in zip(prior,items):
            assert i.GetPosition() == p.VECTOR2I(2*anchor.x-q.x,q.y), name


def main():
    from place_rev12 import bounds, diagram
    source, checkpoint, out = map(Path,sys.argv[1:])
    from frozen_design import check_output_file
    check_output_file(out)
    assert source.read_bytes() == checkpoint.read_bytes(), "Board changed after checkpoint"
    board = p.LoadBoard(str(source))
    before = electrical(board)
    old_outline = outline(board)
    ntracks = len(board.GetTracks())
    assert ntracks == 0, "Review the divider move if the board has routed copper"
    footprints = refs(board)
    original = {k: (fp.GetPosition(), fp.GetOrientationDegrees())
                for k, fp in footprints.items()}
    r9, r10 = (footprints[k].GetPosition() for k in ("R9","R10"))
    footprints["R10"].Move(p.VECTOR2I(0,r9.y-r10.y))
    legend(board,footprints)
    add_groups(board,footprints)
    assert electrical(board) == before
    assert len(board.GetTracks()) == ntracks
    p.SaveBoard(str(out),board)
    loaded = p.LoadBoard(str(out))
    assert electrical(loaded) == before
    assert outline(loaded) == old_outline
    for k, fp in refs(loaded).items():
        xy, angle = original[k]
        assert fp.GetPosition() == (p.VECTOR2I(xy.x,r9.y) if k == "R10" else xy), k
        assert fp.GetOrientationDegrees() == angle, k
    assert len(loaded.Groups()) == len(GROUPS)
    verify_transforms(loaded)
    diagram(out.with_name("Rev1.2_Functional_Blocks.svg"), {k: bounds(v) for k,v in footprints.items()},
            grouped=True)
    print(f"{len(footprints)} footprints, {len(loaded.Groups())} native groups, no electrical changes")
    print(f"{sum(fp.Reference().IsVisible() for fp in footprints.values())} visible native silk references")


if __name__ == "__main__":
    main()

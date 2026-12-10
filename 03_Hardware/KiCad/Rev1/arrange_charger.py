"""Update only the charger footprints and add native board groups."""
from pathlib import Path
import re
import sys
from tempfile import TemporaryDirectory

import pcbnew as p

from extend_rev13_pcb import objects, point, reference
from footprint_standard import apply_native_fields
from fit_silkscreen import body_box, candidates, solve
from place_rev12 import coords, item_bounds, pt

GROUPS = {
    "12 USB-C and CC": ("J1", "R60", "R61"),
    "13 Charge IC and power": ("U1", "C60", "C61", "R62", "R63", "R65"),
    "14 Charge status": ("D4", "R64"),
    "15 Pack temperature": ("TP22", "TP23"),
}
PLACEMENT = {
    "R61": (150.2, 110.75, 180),
    "U1": (153.85, 103.95, 180),
    "C60": (157.05, 104.75, 0),
    "C61": (150.45, 104.75, 180),
    "R62": (155.9, 101.9, 0),
    "R63": (151.05, 101.9, 180),
    "R65": (150.25, 121.0, 180),
    "D4": (156.7, 122.0, 0),
    "R64": (155.15, 119.25, 0),
    "TP22": (148.6, 107.2, 0),
    "TP23": (145.65, 107.2, 0),
}
REFS = set().union(*GROUPS.values())


def group_name(block):
    m = re.match(r'\(group "([^"]+)"', block)
    return m[1] if m else None


def selected(b):
    f = [item for item in b.GetFootprints() if item.GetReference() in REFS]
    result = {item.GetReference(): item for item in f}
    assert len(f) == len(REFS) and result.keys() == REFS
    return result


def pin_signature(footprint):
    return sorted((a.GetNumber(), a.GetNetname(), a.GetAttribute(),
                   a.GetSize().x, a.GetSize().y, a.GetDrillSize().x,
                   a.GetDrillSize().y, a.GetLayerSet().FmtBin())
                  for a in footprint.Pads())


def fit_legend(board, footprints):
    polygon = p.SHAPE_POLY_SET()
    assert board.GetBoardPolygonOutlines(polygon, False)
    def on_board(x, y):
        return polygon.Contains(pt(x, y))
    candidates_fp = {}
    all_fp = list(board.GetFootprints())
    pads = [item_bounds(z) for f in all_fp for z in f.Pads() if z.GetLayerSet().Contains(p.F_Mask)]
    bodies = {f.m_Uuid.AsString(): body_box(f) for f in all_fp if not f.IsFlipped()}
    silk = [item_bounds(g) for f in all_fp for g in f.GraphicalItems()
            if g.GetLayer() == p.F_SilkS and g.GetClass() != "PCB_FIELD"]
    silk.extend(item_bounds(f.Reference()) for f in all_fp if f.GetReference() not in REFS
                and f.Reference().IsVisible() and f.Reference().GetLayer() == p.F_SilkS)
    silk.extend(item_bounds(g) for g in board.GetDrawings() if g.GetLayer() == p.F_SilkS)
    for ref, f in sorted(footprints.items()):
        field = apply_native_fields(f)
        key = f.m_Uuid.AsString()
        body = bodies[key]
        # Restrict geometry tests to the local legend neighbourhood.
        def near(b):
            return b[2] > body[0] - 5 and b[0] < body[2] + 5 and b[3] > body[1] - 5 and b[1] < body[3] + 5
        options = candidates(field, body, coords(field.GetPosition()),
                             [a for a in pads if near(a)],
                             [a for k, a in bodies.items() if k != key and near(a)],
                             [a for a in silk if near(a)], on_board)
        assert options, f"No clear legend position near {ref}"
        candidates_fp[ref] = options[:500]
    chosen = solve(candidates_fp)
    assert chosen, "Review charger legend placement"
    for ref, (_, angle, x, y, _) in chosen.items():
        apply_native_fields(footprints[ref], pt(x, y), angle)


def verify(board, old_signature):
    fps = selected(board)
    assert {r: pin_signature(f) for r, f in fps.items()} == old_signature
    delta = point(.731, .479)
    for ref, footprint in fps.items():
        field = footprint.Reference()
        assert field.IsVisible() and field.GetLayer() == p.F_SilkS
        assert field.GetTextSize() == point(.8, .8)
        assert field.GetTextThickness() == p.FromMM(.15)
        assert not footprint.Value().IsVisible()
        items = [field, footprint.Value(), *footprint.Pads(), *footprint.GraphicalItems()]
        origin = footprint.GetPosition()
        before = [i.GetPosition() for i in items]
        field.SetPosition(before[0] + delta)
        assert footprint.GetPosition() == origin and [i.GetPosition() for i in items[1:]] == before[1:]
        field.SetPosition(before[0])
        footprint.Move(delta)
        assert [i.GetPosition() for i in items] == [pos + delta for pos in before], ref
        footprint.Move(-delta)
        footprint.Rotate(origin, p.EDA_ANGLE(90, p.DEGREES_T))
        assert [i.GetPosition() for i in items] == [
            origin + p.VECTOR2I(y, -x) for x, y in (pos - origin for pos in before)], ref
        footprint.Rotate(origin, p.EDA_ANGLE(-90, p.DEGREES_T))
        footprint.Flip(origin, p.FLIP_DIRECTION_LEFT_RIGHT)
        assert field.GetLayer() == p.B_SilkS
        assert [i.GetPosition() for i in items] == [
            p.VECTOR2I(2 * origin.x - pos.x, pos.y) for pos in before], ref
        footprint.Flip(origin, p.FLIP_DIRECTION_LEFT_RIGHT)
    for group in board.Groups():
        if group.GetName() not in GROUPS:
            continue
        members = list(group.GetItems())
        assert {f.GetReference() for f in members} == set(GROUPS[group.GetName()])
        before = [f.GetPosition() for f in members]
        group.Move(delta)
        assert [f.GetPosition() for f in members] == [pos + delta for pos in before]
        group.Move(-delta)


def arrange(source, target):
    from frozen_design import check_output_file
    check_output_file(target)
    raw = source.read_bytes().decode("utf-8")
    board = p.LoadBoard(str(source))
    fp = selected(board)
    assert fp["J1"].GetPosition() == point(156.8, 112.5)
    assert fp["J1"].GetOrientationDegrees() == 90
    assert fp["R60"].GetPosition() == point(150.15, 113.775)
    before = {ref: pin_signature(f) for ref, f in fp.items()}
    # Do not strand a routed connection to a pad being moved.
    moving = {z.GetPosition().Format() for r in PLACEMENT for z in fp[r].Pads()}
    assert not any(q.Format() in moving for t in board.GetTracks()
                   for q in (t.GetStart(), t.GetEnd())), "A charger pad has been routed."
    for ref, (x, y, angle) in PLACEMENT.items():
        f = fp[ref]
        assert not f.IsLocked() and not f.IsFlipped()
        f.SetOrientationDegrees(angle)
        f.SetPosition(point(x, y))
    fit_legend(board, fp)
    for name, refs in GROUPS.items():
        assert name not in {g.GetName() for g in board.Groups()}
        group = p.PCB_GROUP(board)
        group.SetName(name)
        board.Add(group)
        for ref in refs:
            assert fp[ref].GetParentGroup() is None
            group.AddItem(fp[ref])
    with TemporaryDirectory() as folder:
        candidate = Path(folder) / "arranged.kicad_pcb"
        assert p.SaveBoard(str(candidate), board)
        blocks = [b for _, _, b in objects(candidate.read_bytes().decode())]
    fps = {reference(b): b for b in blocks if b.startswith("(footprint ") and reference(b) in REFS}
    groups = {group_name(b): b for b in blocks if group_name(b) in GROUPS}
    assert fps.keys() == REFS and groups.keys() == GROUPS.keys()
    changed = [(a, b, fps[reference(item)]) for a, b, item in objects(raw)
               if item.startswith("(footprint ") and reference(item) in REFS]
    assert len(changed) == len(REFS)
    patched = raw
    for a, b, new in reversed(changed):
        patched = patched[:a] + new + patched[b:]
    end = patched.rfind(")")
    patched = patched[:end] + "".join("\t" + b + "\n" for b in groups.values()) + patched[end:]
    def unchanged(text):
        return [b for _, _, b in objects(text)
                if group_name(b) not in GROUPS
                and not (b.startswith("(footprint ") and reference(b) in REFS)]
    assert unchanged(raw) == unchanged(patched)
    target.write_bytes(patched.encode("utf-8"))
    verify(p.LoadBoard(str(target)), before)
    print(f"Verified {len(REFS)} native references and {len(GROUPS)} groups; all other board objects unchanged.")


if __name__ == "__main__":
    arrange(*(Path(path).resolve() for path in sys.argv[1:]))

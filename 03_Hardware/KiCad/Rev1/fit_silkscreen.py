"""Fit native legend fields on the existing, unrouted board."""

from math import hypot
from pathlib import Path
import re
import sys

import pcbnew as p

from organize_rev12 import electrical, outline, refs
from place_rev12 import coords, gap, in_board, item_bounds, pt
from footprint_standard import apply_native_fields


def combined(items):
    return (min(a[0] for a in items), min(a[1] for a in items),
            max(a[2] for a in items), max(a[3] for a in items))


def body_box(fp):
    fab = p.B_Fab if fp.IsFlipped() else p.F_Fab
    shapes = [item_bounds(g) for g in fp.GraphicalItems()
              if isinstance(g, p.PCB_SHAPE) and g.GetLayer() == fab]
    if shapes:
        return combined(shapes)
    pads = [item_bounds(a) for a in fp.Pads() if a.GetAttribute() != p.PAD_ATTRIB_NPTH]
    if pads:
        return combined(pads)
    x, y = coords(fp.GetPosition())
    hole, = fp.Pads()
    r = p.ToMM(hole.GetDrillSize().x)/2
    return x-r, y-r, x+r, y+r


def avoid_box(area, boxes, margin):
    x, y, xx, yy = area
    return any(x < b[2]+margin and xx > b[0]-margin and y < b[3]+margin
               and yy > b[1]-margin and gap(area,b) < margin for b in boxes)


def candidates(field, body, position, pads, other_bodies, silk, fits=in_board):
    x0,y0,x1,y1 = body
    cx,cy = (x0+x1)/2,(y0+y1)/2
    options = []
    for angle in (0,90):
        field.SetPosition(pt(cx,cy))
        field.SetTextAngleDegrees(angle)
        a,b,c,d = item_bounds(field)
        local = a-cx,b-cy,c-cx,d-cy
        minimum = .16
        for radius in range(23):
            step = radius*.15
            for side in range(4):
                for t in range(-24,25):
                    along = t*.15
                    if side == 0:
                        x,y = cx+along,y0-local[3]-minimum-step
                    elif side == 1:
                        x,y = cx+along,y1-local[1]+minimum+step
                    elif side == 2:
                        x,y = x0-local[2]-minimum-step,cy+along
                    else:
                        x,y = x1-local[0]+minimum+step,cy+along
                    box = x+local[0],y+local[1],x+local[2],y+local[3]
                    if not all(fits(xx,yy) for xx in (box[0]-.18,box[2]+.18)
                               for yy in (box[1]-.18,box[3]+.18)):
                        continue
                    if avoid_box(box,pads,.165) or avoid_box(box,other_bodies,.1) or avoid_box(box,silk,.10):
                        continue
                    distance = gap(box,body)
                    score = distance + max(0,distance-1.0)*.8
                    score += .20*hypot(x-cx,y-cy) + (.105 if angle else 0)
                    score += .022*hypot(x-position[0],y-position[1])
                    options.append((score,angle,x,y,box))
    return sorted(options)


def solve(choices):
    steps = 0

    def search(left):
        nonlocal steps
        if not left:
            return {}
        steps += 1
        if steps > 2500:
            return None
        name = min(left,key=lambda n:(n not in {"L3","L1","C33"},
                                     sum(c[0]<left[n][0][0]+.8 for c in left[n]),
                                     len(left[n]),-left[n][0][0],n))
        for candidate in left[name]:
            remaining = {}
            box = candidate[4]
            for key, opts in left.items():
                if key == name:
                    continue
                reduced = [c for c in opts if not avoid_box(c[4],[box],.10)]
                if not reduced:
                    break
                remaining[key] = reduced
            else:
                result = search(remaining)
                if result is not None:
                    result[name] = candidate
                    return result
            if steps > 2500:
                break
        return None

    return search(choices)


def place(board, footprints):
    removed = 0
    optional = {}
    for name, fp in footprints.items():
        # Only nonpolar passive strokes may be removed to clear a field.
        if re.fullmatch(r"[RCL]\d+|JP2",name):
            optional[name] = [g for g in fp.GraphicalItems()
                              if isinstance(g,p.PCB_SHAPE) and g.GetLayer() in (p.F_SilkS,p.B_SilkS)]
    for flip, side, mask in ((False,p.F_SilkS,p.F_Mask),(True,p.B_SilkS,p.B_Mask)):
        side_fps = {name:fp for name,fp in footprints.items() if fp.IsFlipped()==flip}
        bodies = {name:body_box(fp) for name,fp in side_fps.items()}
        pads = [item_bounds(a) for fp in footprints.values() for a in fp.Pads()
                if a.GetLayerSet().Contains(mask)]
        pads += [item_bounds(g) for fp in footprints.values() for g in fp.GraphicalItems()
                 if g.GetLayer()==mask]
        silk = [item_bounds(g) for n,fp in side_fps.items() for g in fp.GraphicalItems()
                if g.GetLayer()==side and g not in optional.get(n,())]
        silk += [item_bounds(g) for g in board.GetDrawings() if g.GetLayer()==side]
        choices = {}
        for name,fp in sorted(side_fps.items()):
            f = apply_native_fields(fp)
            old = coords(f.GetPosition())
            other = [b for n,b in bodies.items() if n!=name]
            opts = candidates(f,bodies[name],old,pads,other,silk)
            if not opts:
                raise ValueError(f"No clear candidate near {name}")
            choices[name] = opts[:500]
        chosen = solve(choices)
        if chosen is None:
            raise ValueError(f"No complete placement on {p.BOARD_GetStandardLayerName(side)}")
        for name, (_,angle,x,y,box) in sorted(chosen.items()):
            f = side_fps[name].Reference()
            f.SetPosition(pt(x,y))
            f.SetTextAngleDegrees(angle)
            print(f"{name}: {x:.2f}, {y:.2f}, {angle:2} deg; {gap(box,bodies[name]):.2f} mm from body")
        field_boxes = [item_bounds(fp.Reference()) for fp in side_fps.values()]
        for name, fp in side_fps.items():
            for g in optional.get(name,()):
                if avoid_box(item_bounds(g),field_boxes,.14):
                    fp.Delete(g)
                    removed += 1
    print(f"Removed {removed} conflicting passive silk strokes")


def fixed_state(board):
    return (electrical(board), outline(board),
            {n:(fp.GetPosition(),fp.GetOrientationDegrees()) for n,fp in refs(board).items()},
            sorted((g.GetName(),sorted(f.GetReference() for f in g.GetItems())) for g in board.Groups()),
            len(board.GetTracks()))


def main():
    checkpoint, out = (Path(a).resolve() for a in sys.argv[1:])
    from frozen_design import check_output_file
    check_output_file(out)
    b = p.LoadBoard(str(checkpoint))
    prior = fixed_state(b)
    place(b,refs(b))
    assert fixed_state(b)==prior
    p.SaveBoard(str(out),b)
    b = p.LoadBoard(str(out))
    assert fixed_state(b)==prior
    assert len(b.GetFootprints())==54
    for fp in b.GetFootprints():
        f = fp.Reference()
        assert f.IsVisible() and f.GetLayer() in (p.F_SilkS,p.B_SilkS)
        assert f.GetTextSize()==p.VECTOR2I(p.FromMM(.8),p.FromMM(.8))
        assert f.GetTextThickness()==p.FromMM(.15)
    print("Verified 54/54 native references in the saved PCB")


if __name__ == "__main__":
    main()

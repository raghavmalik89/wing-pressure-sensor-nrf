"""Export closed envelope gauges without an external mesh or CAD dependency."""
import math
import re
import struct
from collections import Counter
from pathlib import Path

root = Path(__file__).resolve().parent
dim = {k:float(v) for k,v in re.findall(r"^(\w+) = ([\d.]+);", (root/"fit.scad").read_text(), re.M)}


def write(name, outline, height, span):
    low = [(x,y,0) for x,y in outline]
    high = [(x,y,height) for x,y in outline]
    mid = tuple(sum(coords)/len(low) for coords in zip(*low))
    top = (*mid[:2],height)
    triangles = []
    for i in range(len(low)):
        j = (i+1)%len(low)
        triangles += [(mid,low[j],low[i]),(top,high[i],high[j]),
                      (low[i],low[j],high[j]),(low[i],high[j],high[i])]
    edges = Counter(tuple(sorted((t[i-1],t[i]))) for t in triangles for i in range(3))
    assert set(edges.values()) == {2}
    assert all(math.isclose(max(v)-min(v),d) for v,d in zip(zip(*(low+high)),(*span,height)))
    with (root/(name+".stl")).open("wb") as f:
        f.write(name.encode().ljust(80,b"\0"))
        f.write(struct.pack("<I",len(triangles)))
        for a,b,c in triangles:
            u,v = (tuple(y-x for x,y in zip(a,end)) for end in (b,c))
            cross = tuple(u[(i+1)%3]*v[(i+2)%3]-u[(i+2)%3]*v[(i+1)%3] for i in range(3))
            assert math.hypot(*cross) > 0
            normal = tuple(x/math.hypot(*cross) for x in cross)
            f.write(struct.pack("<12fH",*normal,*a,*b,*c,0))
    print(name, len(triangles), "triangles; closed mesh; checked span", (*span,height))


if __name__ == "__main__":
    l,w,r = (dim[k] for k in ("pcb_l","pcb_w","pcb_r"))
    # Traverse the four corners counterclockwise in the XY plane.
    corners = [(l-r,r,270),(l-r,w-r,0),(r,w-r,90),(r,r,180)]
    pts = [(cx+r*math.cos(math.radians(theta)),cy+r*math.sin(math.radians(theta)))
           for cx,cy,start in corners for theta in range(start,start+91,9)]
    write("Dummy_PCB_Outline",pts,dim["pcb_t"],(l,w))
    l,w = (dim[k] for k in ("bat_l","bat_w"))
    write("Dummy_Battery_Envelope",[(0,0),(l,0),(l,w),(0,w)],dim["bat_h"],(l,w))

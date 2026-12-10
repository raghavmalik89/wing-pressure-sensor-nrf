"""Generate the two covers from the same primitives used in the editable CAD."""
from collections import Counter
from itertools import product
from pathlib import Path
import math
import struct

import numpy as np


OUT = Path(__file__).resolve().parent
# PCB X=100 maps to X=0. PCB Y=112.5 maps to Y=0. Dimensions in mm.
HOLES = [(14.5, -9.5), (14.5, 9.5), (35.825, -.025)]
CASE_SCREWS = list(product((18., 52.), (-15.2, 15.2)))
PARTS = {"USB": (56.8, 0.), "SW1": (41.725, -.025), "D3": (58.2, -8.575),
         "D4": (58.2, 8.45), "U5": (23.5, 9.275)}
BATTERY = (23.5, -11., 2.1, 58.5, 11., 10.1)
PCB_Z, PCB_T = 13., .8
SEAM, HEIGHT, CEILING = 11.6, 19.7, 18.
LEFT, RIGHT, HALF_Y, RADIUS = -2.2, 62.0, 17.5, 6.


def prism_sdf(x, y, z, c, size, r):
    a = abs(x-c[0]) - size[0]/2 + r
    b = abs(y-c[1]) - size[1]/2 + r
    plane = np.hypot(np.maximum(a, 0), np.maximum(b, 0)) + np.minimum(np.maximum(a, b), 0) - r
    return np.maximum(plane, abs(z-c[2]) - size[2]/2)


def numbers(values):
    return "["+",".join(f"{x:.6g}" for x in values)+"]"


def rr(c, size, r, axis="z"):
    angle = (90, 0, 90) if axis == "x" else (0, 0, 0)
    def sdf(x, y, z):
        if axis == "x":
            return prism_sdf(y, z, x, (c[1], c[2], c[0]), size, r)
        return prism_sdf(x, y, z, c, size, r)
    return sdf, f"translate({numbers(c)}) rotate({numbers(angle)}) rr({numbers(size)},{r});"


def box(x0, y0, z0, x1, y1, z1):
    c = ((x0+x1)/2, (y0+y1)/2, (z0+z1)/2)
    size = (x1-x0, y1-y0, z1-z0)
    return (lambda x, y, z: prism_sdf(x, y, z, c, size, 0),
            f"translate({numbers(c)}) cube({numbers(size)},center=true);")


def cylinder(x0, y0, z0, z1, r):
    return (lambda x, y, z: np.maximum(np.hypot(x-x0, y-y0)-r, np.maximum(z0-z, z-z1)),
            f"translate({numbers((x0,y0,z0))}) cylinder(h={z1-z0:.6g},r={r});")


def union(*items):
    def sdf(x, y, z):
        result = items[0][0](x, y, z)
        for func, _ in items[1:]:
            result = np.minimum(result, func(x, y, z))
        return result
    return sdf, "union(){\n"+"\n".join(cmd for _, cmd in items)+"\n}"


def difference(solid, *tools):
    def sdf(x, y, z):
        result = solid[0](x, y, z)
        for tool, _ in tools:
            result = np.maximum(result, -tool(x, y, z))
        return result
    return sdf, "difference(){\n"+solid[1]+"\n"+"\n".join(cmd for _, cmd in tools)+"\n}"


def envelope(z0, z1, inset=0):
    return rr(((LEFT+RIGHT)/2, 0, (z0+z1)/2),
              (RIGHT-LEFT-2*inset, 2*(HALF_Y-inset), z1-z0), RADIUS-inset)


def model():
    bottom_shell = difference(envelope(0, SEAM), envelope(1.8, SEAM+.2, 1.6))
    shelf = difference(envelope(11.04, SEAM), envelope(10.99, SEAM+.1, 2.9))
    tongue = difference(envelope(11.45, 12.65, 1.87), envelope(11.4, 12.7, 2.9),
                        *(cylinder(x, y, 11.59, 12.8, 2.65) for x, y in CASE_SCREWS))
    cradles = [
        box(24., q, 1.75, 57.4, q+.8, 3.25) for q in (-12.25, 11.45)
    ] + [box(22.35,-9,1.75,23.05,9,3.25), box(58.95,-9,1.75,59.65,6,3.25)]
    posts = [cylinder(x,y,0,SEAM,2.23) for x,y in CASE_SCREWS]
    bottom_bores = [tool for x,y in CASE_SCREWS for tool in
                    (cylinder(x,y,-1,SEAM+.3,1.25), cylinder(x,y,-1,1.85,2.03))]
    base = difference(union(bottom_shell, shelf, tongue, *cradles, *posts), *bottom_bores)

    shell = difference(envelope(SEAM, HEIGHT), envelope(SEAM-.3, CEILING, 1.6))
    lid_posts = [cylinder(x,y,SEAM,CEILING+.25,2.23) for x,y in CASE_SCREWS]
    supports = [cylinder(x,y,PCB_Z+PCB_T,CEILING+.25,2.23) for x,y in HOLES]
    baffle = box(23.8,13.4,15.5,28.0,14.3,CEILING+.2)
    # The full USB opening starts inside the connector body reserve.
    usb = rr((61.,0.,15.55),(10.6,4.8,5.0),.8,"x")
    plug_recess = rr((62.05,0.,15.55),(14.2,7.2,2.0),1.2,"x")
    pressure = box(24.9,15.1,16.0,27.0,18.2,17.1)
    sw = cylinder(*PARTS["SW1"],CEILING-.15,HEIGHT+.2,1.8)
    led = [cylinder(*PARTS[k],CEILING-.15,HEIGHT+.2,1.) for k in ("D3","D4")]
    board_bores = [cylinder(x,y,PCB_Z+PCB_T-.25,17.32,.84) for x,y in HOLES]
    lid_bores = [cylinder(x,y,SEAM-.2,16.95,.84) for x,y in CASE_SCREWS]
    lid = difference(union(shell,*lid_posts,*supports,baffle),usb,plug_recess,pressure,sw,*led,*board_bores,*lid_bores)
    return lid, base


def write_scad(lid, base):
    src = """// Units: mm. Select top, bottom, or assembly.
part = "assembly";
$fn=64;
module rr(s,r) {
  linear_extrude(height=s[2],center=true)
    hull() for (x=[r-s[0]/2,s[0]/2-r], y=[r-s[1]/2,s[1]/2-r])
      translate([x,y]) circle(r=r);
}
"""
    src += "module top(){\n"+lid[1]+"\n}\nmodule bottom(){\n"+base[1]+"\n}\n"
    src += f'''if(part=="top") translate([0,0,{HEIGHT}]) rotate([180,0,0]) top();
if(part=="bottom") bottom();
if(part=="assembly") {{
  color("silver") bottom();
  color("lightblue",.55) top();
  color("seagreen") translate([30,0,{PCB_Z + PCB_T/2}]) rr([60,25,.8],3);
  color("gold",.8) translate([41,0,6.1]) cube([35,22,8],center=true);
}}
'''
    (OUT/"Enclosure.scad").write_text(src, encoding="ascii")


CORNER = np.array(((0,0,0),(1,0,0),(0,1,0),(1,1,0),
                   (0,0,1),(1,0,1),(0,1,1),(1,1,1)))
TET = ((0,1,3,7),(0,3,2,7),(0,2,6,7),(0,6,4,7),(0,4,5,7),(0,5,1,7))


def mesh(sdf, step=.27):
    origin = np.array((LEFT-.732147,-HALF_Y-.618613,-.713159))
    stop = (RIGHT+.8, HALF_Y+.7, HEIGHT+.8)
    grid = [np.arange(a,b,step,dtype=np.float64) for a,b in zip(origin,stop)]
    f = sdf(grid[0][:,None,None],grid[1][None,:,None],grid[2][None,None,:])
    bits = f < 0
    adjacent = [bits[i:i+bits.shape[0]-1,j:j+bits.shape[1]-1,k:k+bits.shape[2]-1]
                for i,j,k in CORNER]
    idx = np.argwhere(np.logical_or.reduce(adjacent) & ~np.logical_and.reduce(adjacent))
    vertices, faces, cache = [], [], {}
    strides = (f.shape[1]*f.shape[2],f.shape[2],1)
    flat = f.ravel()
    ico = [tuple(x) for x in CORNER.tolist()]
    offsets = [sum(x*y for x,y in zip(c,strides)) for c in ico]
    for ii,jj,kk in idx.tolist():
        cell = ii*strides[0]+jj*strides[1]+kk
        vals = [float(flat[cell+o]) for o in offsets]
        def cut(a,b):
            lo, hi = sorted((cell+offsets[a],cell+offsets[b]))
            if (lo,hi) not in cache:
                frac = vals[a]/(vals[a]-vals[b])
                va,vb = ico[a],ico[b]
                v = (grid[0][ii]+step*(va[0]+frac*(vb[0]-va[0])),
                     grid[1][jj]+step*(va[1]+frac*(vb[1]-va[1])),
                     grid[2][kk]+step*(va[2]+frac*(vb[2]-va[2])))
                cache[lo,hi]=len(vertices)
                vertices.append(v)
            return cache[lo,hi]
        for t in TET:
            inside = [q for q in t if vals[q]<0]
            outside = [q for q in t if vals[q]>=0]
            if not inside or not outside:
                continue
            if len(inside)==1:
                a, = inside
                tris = [tuple(cut(a,b) for b in outside)]
            elif len(outside)==1:
                b, = outside
                tris = [tuple(cut(a,b) for a in inside)]
            else:
                a,b = inside
                c,d = outside
                ac,ad,bc,bd = cut(a,c),cut(a,d),cut(b,c),cut(b,d)
                tris = [(ac,ad,bd),(ac,bd,bc)]
            u,v = ico[inside[0]],ico[outside[0]]
            hint = tuple(b-a for a,b in zip(u,v))
            for tri in tris:
                faces.append((*tri,*hint))
    verts = np.asarray(vertices,dtype=np.float32)
    fs = np.asarray(faces,dtype=np.int32)
    triangles = fs[:,:3].copy()
    a,b,c = (verts[triangles[:,i]] for i in range(3))
    norm = np.cross(b-a,c-a)
    reverse = np.einsum("ij,ij->i",norm,fs[:,3:]) < 0
    triangles[reverse,1],triangles[reverse,2] = triangles[reverse,2].copy(),triangles[reverse,1].copy()
    edges = np.vstack([triangles[:,pair] for pair in [(0,1),(1,2),(2,0)]])
    edges.sort(axis=1)
    _, counts = np.unique(edges,axis=0,return_counts=True)
    assert np.all(counts==2), Counter(counts)
    return verts,triangles


def write_stl(name, verts, faces, top=False):
    if top:
        verts[:,1] *= -1
        verts[:,2] = HEIGHT-verts[:,2]
    verts[:,2] -= np.min(verts[:,2])
    data = np.zeros(len(faces),dtype=np.dtype([("normal","<f4",(3,)),("v","<f4",(3,3)),("attr","<u2")]))
    data["v"] = verts[faces]
    a,b,c = (data["v"][:,i] for i in range(3))
    n = np.cross(b-a,c-a)
    length = np.linalg.norm(n,axis=1)
    assert np.all(length>0), "Degenerate triangles"
    assert np.sum(np.einsum("ij,ij->i",a,np.cross(b,c)),dtype=np.float64)>0
    data["normal"] = n/length[:,None]
    with (OUT/name).open("wb") as handle:
        handle.write(name.encode().ljust(80,b"\0")+struct.pack("<I",len(faces)))
        data.tofile(handle)
    print(name, len(faces), "triangles, closed; span", np.round(np.ptp(verts,axis=0),3))


def verify(lid, base):
    lf,bf = lid[0],base[0]
    x,y,z = np.meshgrid(np.linspace(23.5,58.5,71),np.linspace(-11,11,45),
                        np.linspace(2.1,10.1,17),indexing="ij")
    assert (lf(x,y,z)>0).all() and (bf(x,y,z)>0).all(), "Battery intersects shell"
    x,y = np.meshgrid(np.linspace(0,60,241),np.linspace(-12.5,12.5,101),indexing="ij")
    inside = prism_sdf(x,y,PCB_Z+.4,(30,0,PCB_Z+.4),(60,25,PCB_T),3)<=0
    for z in (13.05,13.4,13.75):
        assert (lf(x[inside],y[inside],z)>0).all()
        assert (bf(x[inside],y[inside],z)>0).all(), "Board intersects either cover"
    for x,y in HOLES:
        assert lf(x,y,15)>0 and lf(x+1.35,y,15)<0
    for x,y in CASE_SCREWS:
        assert bf(x,y,1)>0 and bf(x,y,9)>0 and lf(x,y,14)>0
    yy,zz = np.meshgrid(np.linspace(-4.2,4.2,19),np.linspace(14.22,16.78,9))
    assert all((lf(x,yy,zz)>0).all() for x in (60.4,61.2,61.9)), "Plug blade blocked"
    yy,zz = np.meshgrid(np.linspace(-6.6,6.6,21),np.linspace(12.35,18.75,13))
    assert all((lf(x,yy,zz)>0).all() for x in (61.08,61.5,61.9)), "Plug recess blocked"
    assert (lf(25.95,np.linspace(14.35,17.8,20),16.55)>0).all(), "Pressure inlet blocked"
    assert lf(25.95,13.85,16.55)<0 and lf(25.95,13.85,15.35)>0
    x,y,z = np.meshgrid(np.arange(LEFT,RIGHT,.28),np.arange(-HALF_Y,HALF_Y,.28),
                        np.arange(SEAM+.03,12.75,.12),indexing="ij")
    assert not ((lf(x,y,z)<0)&(bf(x,y,z)<0)).any(), "Cover registration overlap"
    print("Analytic checks: battery, board, seven screw bores, USB blade path and cover registration.")


if __name__ == "__main__":
    lid, base = model()
    verify(lid,base)
    write_scad(lid,base)
    for name, part, top in [("Top_Cover.stl",lid,True),("Bottom_Cover.stl",base,False)]:
        write_stl(name,*mesh(part[0]),top)

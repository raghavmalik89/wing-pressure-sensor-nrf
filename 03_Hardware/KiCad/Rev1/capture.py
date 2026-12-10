"""Build the review snapshot and compare its KiCad netlist with capture intent."""
import argparse
import json
import re
import uuid
import xml.etree.ElementTree as ET
from pathlib import Path

ROOT = Path(__file__).resolve().parent
BASE = "Wing_Rev1"
LIB = "WingRev1"
BOARD_FEATURES = {"J3"}
OPTIONAL_CLOCK = {"C38", "C39", "Y2"}
def q(value):
    return json.dumps(str(value), ensure_ascii=False)

def uid(key):
    return str(uuid.uuid5(uuid.NAMESPACE_URL, "wing-pressure/rev1/" + key))

def grid(value):
    return round(round(value / 1.27) * 1.27, 4)

def effects(size=1.27, extra=""):
    return f"(effects (font (size {size} {size})) {extra})"

def prop(name, value, x, y, hide=False):
    return f'(property {q(name)} {q(value)} (at {x:.4f} {y:.4f} 0) {effects(1.0, "(hide yes)" if hide else "")})'

class Circuit:
    def __init__(self):
        self.parts = []
        self.labels = {}
    def part(self,ref,value,footprint,x,y,left,right,dnp=False):
        self.parts.append((ref,value,footprint or "",grid(x),grid(y),left,right,dnp,False))
    def two(self,ref,value,footprint,x,y,net1,net2,dnp=False):
        self.parts.append((ref,value,footprint or "",grid(x),grid(y),[("1","~","passive",net1)],[("2","~","passive",net2)],dnp,True))

    def build(self):
        from frozen_design import check_output_directory
        check_output_directory(ROOT)
        from drawing import build
        master = ROOT/(BASE+".kicad_sch")
        if master.exists() and re.search(r'\(rev "1\.[a-z0-9]+\b', master.read_text(encoding="utf-8")):
            raise SystemExit("Preserve the versioned schematic. Do not regenerate over manual edits.")
        if {part[0] for part in self.parts if part[7]} != OPTIONAL_CLOCK:
            raise ValueError("Only the optional low-frequency crystal circuit can be DNP.")
        obsolete = {"J1","U1","JP1","Q1","Q2","Q3","Q4","R7","R11","R12"}
        if obsolete & {part[0] for part in self.parts}:
            raise ValueError("Obsolete charging or switched-divider part.")
        build(self)

    def check(self,filename):
        xml = ET.parse(filename)
        actual = {}
        for net in xml.findall(".//nets/net"):
            for pin in net.findall("node"):
                actual[pin.get("ref")+"."+pin.get("pin")] = net.get("name").rsplit("/",1)[-1]
        errors = [(pin,net,actual.get(pin)) for pin,net in self.labels.items() if actual.get(pin)!=net]
        if errors: raise SystemExit("Netlist mismatch: "+repr(errors))
        print(f"Verified {len(self.labels)} pin/net assignments for {len(self.parts)} symbols")

    def ordered_parts(self):
        refs = set()
        for part in self.parts:
            ref, _, _, _, _, left, right, _, _ = part
            if ref in refs:
                raise ValueError("duplicate "+ref)
            refs.add(ref)
            self.labels.update({f"{ref}.{n}": net for n,_,_,net in left+right if net is not None})
            yield part

if __name__=="__main__":
    import power, radio, sensors
    cli=argparse.ArgumentParser()
    cli.add_argument("--check",type=Path)
    args=cli.parse_args()
    circuit=Circuit()
    for block in [power,radio,sensors]: block.build(circuit)
    if args.check:
        list(circuit.ordered_parts())
        circuit.check(args.check)
    else:
        circuit.build()

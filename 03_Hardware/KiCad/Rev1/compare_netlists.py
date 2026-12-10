"""Compare electrical pin sets and assembly attributes across redraws."""
import argparse
import xml.etree.ElementTree as ET


FORMER_CHARGE_DNP = set("J1 U1 Q1 Q2 R1 R2 D1 C1 R3 R4 R5 R6 R7 C2 R8".split())
SIMPLIFIED_REMOVED = FORMER_CHARGE_DNP | set(
    "JP1 Q3 Q4 R11 R12 TP9 TP14 TP15 TP16 TP18".split()
)


def read(filename):
    root=ET.parse(filename).getroot()
    comps={}
    for c in root.findall("./components/comp"):
        attrs={p.get("name"):p.get("value") for p in c.findall("property")}
        comps[c.get("ref")]=(c.findtext("value"),c.findtext("footprint"),"dnp" in attrs,
                             "exclude_from_bom" in attrs,"exclude_from_board" in attrs)
    nets={}
    for n in root.findall("./nets/net"):
        pins=frozenset((p.get("ref"),p.get("pin")) for p in n.findall("node")
                       if not p.get("ref").startswith("#"))
        if pins:
            nets[pins]=n.get("name").rsplit("/",1)[-1]
    return comps,nets


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("before")
    parser.add_argument("after")
    mode=parser.add_mutually_exclusive_group()
    mode.add_argument("--single-assembly",action="store_true",
                        help="Accept only the reviewed Rev 1 population and jumper changes.")
    mode.add_argument("--simplified",action="store_true",
                      help="Accept only the approved external-charge simplification.")
    mode.add_argument("--errata-138",action="store_true",
                      help="Accept only the grounding of U4 pads 37 and 38.")
    mode.add_argument("--swd-six",action="store_true",
                      help="Accept the Rev 1.2 SWD update and tactile switch identification.")
    args=parser.parse_args()
    a,na=read(args.before)
    b,nb=read(args.after)
    if args.swd_six:
        a["J3"]=("SWD clip lands (provisional)","WingRev1:Pogo_1x06_P2.54mm_Provisional",*a["J3"][2:])
        a["SW1"]=("Tactile 3 x 4 x 2 mm",*a["SW1"][1:])
        ground=next(pins for pins,name in na.items() if name=="GND")
        del na[ground]
        na[ground|{("J3","6")}]="GND"
    if args.errata_138:
        grounded=frozenset({("U4","37"),("U4","38")})
        for pin in grounded:
            del na[frozenset({pin})]
        ground=next(pins for pins,name in na.items() if name=="GND")
        del na[ground]
        na[ground|grounded]="GND"
        print("Expected change: U4.37 and U4.38 move from unconnected to GND.")
    if args.simplified:
        clip_refs={f"TP{i}":str(i) for i in range(1,6)}
        for ref in SIMPLIFIED_REMOVED | clip_refs.keys():
            del a[ref]
        for ref in ("R9","R10"):
            a[ref]=("1M 1%",*a[ref][1:])
        a["TP17"]=("RF probe ground",*a["TP17"][1:])
        a["J3"]=("SWD clip lands (footprint TBD)",None,False,True,False)
        moved={("JP2","1"):"VBAT",("FLG2","1"):"VBAT",("R9","1"):"SYS_IN"}
        expected={}
        for pins,net in na.items():
            expected.setdefault(net,set()).update(
                ("J3",clip_refs[ref]) if ref in clip_refs else (ref,pin)
                for ref,pin in pins if ref not in SIMPLIFIED_REMOVED
                and (ref,pin) not in moved and (ref,pin)!=("U4","5")
            )
        for pin,net in moved.items():
            expected[net].add(pin)
        expected["released P0.03"]={("U4","5")}
        na={frozenset(pins):net for net,pins in expected.items() if pins}
        print("Expected changes: external charge, passive divider, merged clip lands, and no discrete RF sample stub.")
    if args.single_assembly:
        assert a["JP1"][2] and "JP3" in a
        for ref in FORMER_CHARGE_DNP:
            value,fp,dnp,bom,board=a[ref]
            assert dnp, ref
            a[ref]=value,fp,False,bom,board
        a["JP1"]=("CHG ENABLE (OPEN)","Jumper:SolderJumper-2_P1.3mm_Open_Pad1.0x1.5mm",
                  False,True,False)
        del a["JP3"]
        na={frozenset((ref,pin) for ref,pin in pins if ref!="JP3"):name
            for pins,name in na.items()}
        print("Expected changes: fit 15 charger parts, replace JP1 with an open board feature, remove JP3.")
    changes=0
    for ref in sorted(a.keys()|b.keys()):
        if a.get(ref)!=b.get(ref):
            print("Component:",ref,a.get(ref),"->",b.get(ref))
            changes+=1
    for name,old,new in [("Removed pin set",na,nb),("Added pin set",nb,na)]:
        for pins in sorted(old.keys()-new.keys(),key=lambda p:sorted(p)):
            print(name,old[pins],sorted(pins))
            changes+=1
    for pins in sorted(na.keys()&nb.keys(),key=lambda p:sorted(p)):
        if na[pins]!=nb[pins] and len(pins)>1:
            print("Named net:",na[pins],"->",nb[pins],sorted(pins))
            changes+=1
    if changes:
        raise SystemExit(f"{changes} differences")
    print(f"Matched: {len(a)} component records, {len(na)} pin sets, "
          f"{sum(map(len,na))} pins. Sheet prefixes ignored; no unexpected differences.")


if __name__=="__main__":
    main()

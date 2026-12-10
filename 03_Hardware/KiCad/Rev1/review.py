"""Audit captured connections and write the consolidated Rev 1 BOM."""
import argparse
import csv
import re
from pathlib import Path
from capture import BOARD_FEATURES, Circuit, ROOT
import power
import radio
import sensors

FOOTPRINTS = Path("C:/Program Files/KiCad/10.0/share/kicad/footprints")
INVENTORY = {
    "U2": ("Microchip","MCP1700T-3002E/TT","30 reported"),
    "U4": ("Nordic","nRF52832-QFAA-R","10 reported; P0.25/P0.26 reserved for erratum 138"),
    "U5": ("Bosch","BMP581 exact ordering code TBD","4 reported; confirm reel ID and Fig. 32 land pattern"),
    "U6": ("ST","LIS2DW12TR","10 reported"),
    "AE1": ("Johanson","2450AT18A100E","30 reported"),
    "J2": ("JST candidate","SM02B-SRSS-TB","Stocked SH-type horizontal 1.0 mm, 2-pin; verify sample fit and harness polarity"),
    "L3": ("Murata candidate","LQG15HS3N9S02D","50 reported; verify RF"),
    "L5": ("Murata candidate","LQG15HS3N9S02D","Shared with L3"),
    "L4": ("TBD","2.7 nH 0402 RF","No stock evidence"),
    "L2": ("Murata candidate","LQG15HN15NJ02D","50 reported"),
    "L1": ("TBD","10 uH 0603","20 reported; verify current rating"),
    "Y1": ("TBD","32 MHz 2016 8 pF","30 reported; verify MPN and HFXO limits; pads 1/3 signal, 2/4 GND assumed"),
    "Y2": ("TBD","32.768 kHz 3215 9 pF","20 reported; optional"),
    "R9": ("TBD","1 MOhm 1% 0603","Check passive library; same as R10"),
    "R10": ("TBD","1 MOhm 1% 0603","Same as R9"),
    "J3": ("PCB feature","Six inline SWD lands, 2.54 mm","Six-pin clip confirmed; 1.5 x 2.5 mm lands provisional"),
    "SW1": ("TBD","3 x 4 x 2 mm four-pin SMD tactile","Stocked; measure pad geometry and map switch contacts"),
}

def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("netlist",type=Path,help="Current KiCad XML export")
    args=parser.parse_args()
    s = Circuit()
    for block in (power,radio,sensors):
        block.build(s)
    list(s.ordered_parts())
    s.check(args.netlist)
    for ref,fp,left,right in [(p[0],p[2],p[5],p[6]) for p in s.parts]:
        if not fp:
            continue
        lib,name=fp.split(":")
        library = ROOT if lib=="WingRev1" else FOOTPRINTS
        pad_text=(library/(lib+".pretty")/(name+".kicad_mod")).read_text(encoding="utf-8")
        pads=set(re.findall(r'\(pad\s+"([^"]+)"',pad_text))
        expected={pin[0] for pin in left+right}
        if pads != expected:
            raise SystemExit(f"{ref}: pad set {pads} does not match {expected}")
        if ref=="J3":
            geometry=re.findall(r'\(pad "(\d)" smd rect \(at ([\d.]+) 0\) \(size 1\.5 2\.5\) \(layers "F\.Cu" "F\.Mask"\)\)',pad_text)
            assert [(int(n),round(float(x)*100)) for n,x in geometry]==[(n,254*(n-1)) for n in range(1,7)]
            assert "F.Paste" not in pad_text
    # Independently specified pin and population checks.
    critical={
        "J2.1":"VBAT","J2.2":"GND",
        "J3.1":"VDD","J3.2":"GND","J3.3":"SWDIO","J3.4":"SWCLK","J3.5":"nRESET","J3.6":"GND",
        "U2.1":"GND","U2.2":"VDD","U2.3":"SYS_IN",
        "U4.24":"nRESET","U4.25":"SWCLK","U4.26":"SWDIO",
        "U4.30":"ANT_RF","U4.33":"DEC3","U4.46":"DEC4","U4.47":"DCC",
        "U4.37":"GND","U4.38":"GND",
        "L1.1":"DCC","L1.2":"DCDC_MID","L2.1":"DCDC_MID","L2.2":"DEC4",
        "C35.1":"DEC4","C35.2":"GND",
        "U4.34":"XC1","U4.35":"XC2","Y1.1":"XC1","Y1.2":"GND","Y1.3":"XC2","Y1.4":"GND",
        "C36.1":"XC1","C36.2":"GND","C37.1":"XC2","C37.2":"GND",
        "U4.2":"XL1","U4.3":"XL2","Y2.1":"XL1","Y2.2":"XL2",
        "C38.1":"XL1","C38.2":"GND","C39.1":"XL2","C39.2":"GND",
        "U5.1":"PRESS_IOV","U5.2":"SCL","U5.4":"SDA","U5.6":"PRESS_IOV","U5.10":"PRESS_V",
        "U6.7":"GND","U6.12":"ACC_INT",
        "JP2.1":"VBAT","JP2.2":"SYS_IN",
        "R9.1":"SYS_IN","R9.2":"VBAT_ADC","R10.1":"VBAT_ADC","R10.2":"GND",
        "U4.4":"VBAT_ADC","R30.2":"RF_TUNE_IN",
    }
    for pin,net in critical.items():
        assert s.labels[pin]==net, pin
    assert "U4.32" not in s.labels and "U4.5" not in s.labels
    total=0
    with (ROOT/"Assembly_BOM.csv").open("w",newline="",encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["Ref","Value / function","Manufacturer","MPN or selection","Footprint",
                    "Fitted x1","Fitted x5","Availability / action","Status"])
        for ref,value,fp,x,y,left,right,dnp,two in s.parts:
            if ref.startswith(("FLG","TP","H")):
                continue
            fitted=int(not dnp and ref not in BOARD_FEATURES)
            total+=fitted
            maker,mpn,stock=INVENTORY.get(ref,("TBD",value,"Check passive library"))
            state="Land pattern TBD" if not fp else "Pad IDs checked; review drawing"
            if ref in {"Y1","J2"}:
                state="Candidate footprint; actual stock match not verified"
            if ref in BOARD_FEATURES:
                state="Provisional; verify cable order, tip, edge offset and jaw clearance"
            elif dnp:
                state="DNP; optional low-frequency crystal circuit"
            w.writerow([ref,value,maker,mpn,fp,fitted,5*fitted,stock,state])
    print(f"Fitted PCB parts: {total} per board; {5*total} per five boards.")

if __name__=="__main__":
    main()

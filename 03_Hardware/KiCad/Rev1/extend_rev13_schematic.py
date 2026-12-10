"""Add the Rev 1.3 service sheet without redrawing the accepted sheets."""
from pathlib import Path
import re

import drawing as d

P = Path(__file__).resolve().parent
NAME = "05_Charge_Service"
RES = "Resistor_SMD:R_0603_1608Metric"
CAP = "Capacitor_SMD:C_0603_1608Metric"
TP = "TestPoint:TestPoint_Pad_D1.5mm"
USB = "WingRev1:USB_C_16P_Placement_Reserve"
CHARGER = "Package_SON:Texas_DSG0008A_WSON-8-1EP_2x2mm_P0.5mm_EP0.9x1.6mm"
parts = {}


def part(ref, value, footprint, pins, dnp=True):
    parts[ref] = (
        ref, value, footprint, 0, 0,
        [(n, name, typ, net) for n, name, typ, net in pins], [], dnp, False,
    )


def passive(ref, value, fp, a, b):
    part(ref, value, fp, [("1", "~", "passive", a), ("2", "~", "passive", b)])


def build():
    d.FILES += (NAME,)
    d.TITLES += ("USB-C charging and service access",)
    vbus = "USB_VBUS"
    usb_pins = d.stock("Connector:USB_C_Receptacle_USB2.0_16P")[1]
    usb_nets = dict.fromkeys(("A4", "B4", "A9", "B9"), vbus)
    usb_nets.update(dict.fromkeys(("A1", "B1", "A12", "B12", "SH"), "GND"))
    usb_nets.update(A5="USB_CC1", B5="USB_CC2")
    part("J1", "USB-C 16P - footprint TBD", USB,
         [(n, n, "passive", usb_nets.get(n)) for n in usb_pins])
    part("U1", "BQ25170DSG", CHARGER, [
        ("1", "IN", "power_in", vbus), ("2", "ISET", "passive", "CHG_ISET"),
        ("3", "TS", "passive", "CHG_TS"), ("4", "GND", "power_in", "GND"),
        ("5", "STAT", "open_collector", "CHG_STAT"), ("6", "PG", "open_collector", None),
        ("7", "VSET", "passive", "CHG_VSET"), ("8", "OUT", "power_out", "CHG_OUT"),
        ("9", "EP", "passive", "GND"),
    ])
    for ref, value, a, b in [
        ("R60", "5.1k 1%", "USB_CC1", "GND"), ("R61", "5.1k 1%", "USB_CC2", "GND"),
        ("R62", "6.00k 1%", "CHG_ISET", "GND"), ("R63", "36.0k 1%", "CHG_VSET", "GND"),
        ("R64", "2.2k", vbus, "CHG_LED_A"), ("R65", "0R CHG LINK", "CHG_OUT", "VBAT"),
    ]:
        passive(ref, value, RES, a, b)
    passive("C60", "2.2u X7R", CAP, vbus, "GND")
    passive("C61", "2.2u X7R", CAP, "CHG_OUT", "GND")
    passive("C59", "100n X7R", CAP, "BUTTON_N", "GND")
    passive("D4", "Amber charge LED", "LED_SMD:LED_0603_1608Metric", "CHG_STAT", "CHG_LED_A")
    for ref, value, net in [("TP20", "UART_TX", "UART_TX"), ("TP21", "UART_RX", "UART_RX"),
                            ("TP22", "Pack NTC lead", "CHG_TS"), ("TP23", "Pack NTC return", "GND")]:
        part(ref, value, TP, [("1", "~", "passive", net)], dnp=False)
    s = d.Sheet(4, parts, {"VBAT", "BUTTON_N", "UART_TX", "UART_RX"}, {})
    s.text(20, 17, "5 V USB-C sink / charge only", 1.7)
    s.text(96, 17, "Single-cell charger, 50 mA / 4.10 V nominal", 1.7)
    s.place("J1", 29, 48, shape="Connector:USB_C_Receptacle_USB2.0_16P", fields=(29, 26, False))
    s.place("R60", 50, 32, 180)
    s.place("R61", 67, 44)
    s.wire("J1.A5", (50, 40), "R60.1")
    s.wire("J1.B5", (67, 42), (67, 41), "R61.1")
    for n, net in usb_nets.items():
        if net in (vbus, "GND"):
            p = s.pos(f"J1.{n}")
            if not any(s.pos(other) == p for other in s.used):
                s.terminal(f"J1.{n}")
            else:
                s.used.add(f"J1.{n}")
    s.place("U1", 122, 43, box=(10, 10, {
        "l": [("1", -7), ("2", 0), ("7", 6)],
        "r": [("8", -7), ("3", -1), ("5", 4), ("6", 8)],
        "b": [("4", -4), ("9", 4)],
    }))
    s.place("C60", 89, 44)
    s.wire("U1.1", (97, 36), (89, 36), "C60.1")
    s.name_net(vbus, (89, 36))
    s.symbol("#FLG5001", "PWR_FLAG", "", (97, 36), 0, "power:PWR_FLAG",
             (97, 32, False), "no", "no", False)
    s.cache["power:PWR_FLAG"] = d.stock("power:PWR_FLAG")[0]
    s.wire("U1.4", (118, 60), (126, 60), "U1.9")
    s.name_net("GND", (122, 60))
    s.place("C61", 150, 42)
    s.place("R65", 177, 36, 270)
    s.wire("U1.8", (150, 36), "R65.1")
    s.wire("C61.1", (150, 36))
    s.name_net("CHG_OUT", (150, 36))
    s.terminal("R65.2", (186, 36), direction=180)
    s.place("TP22", 176, 58)
    s.place("TP23", 195, 58)
    s.terminal("TP22.1", (176, 63), (182, 63))
    s.terminal("TP23.1", (195, 63))
    s.text(172, 69, "Attach 103AT-2 to the cell. No bypass resistor.")
    s.place("R62", 101, 82)
    s.place("R63", 123, 82)
    s.place("R64", 151, 82)
    s.place("D4", 151, 94, 90, shape="Device:LED", fields=(155, 92, True))
    s.wire("R64.2", (151, 88), "D4.2")
    s.name_net("CHG_LED_A", (151, 88))
    s.text(20, 112, "Button filter and 3 V UART test access", 1.7)
    s.place("C59", 50, 129)
    s.place("TP20", 98, 126)
    s.place("TP21", 135, 126)
    s.text(20, 143, "Default: omit the charger, including R65. Charge externally via the detachable pack.")
    s.text(20, 147, "Fitted variant: open JP2 during charge until operation and termination are verified.")
    s.text(20, 151, "Do not charge until the cell specification, pack protection and temperature limits are verified.")
    return s.finish().replace('(rev "1 - review")(date "2026-12-03")',
                              '(rev "1.3 - review")(date "2026-12-04")')


def prepare():
    from frozen_design import check_output_directory
    check_output_directory(P)
    root_path = P / "Wing_Rev1.kicad_sch"
    mcu_path = P / "02_MCU_RF.kicad_sch"
    service_path = P / (NAME + ".kicad_sch")
    lib_path = P / "WingRev1.kicad_sym"
    assert not service_path.exists(), "Rev 1.3 sheet already exists"
    root = root_path.read_text(encoding="utf-8")
    assert '(rev "1.2 - review")' in root
    sheet = f'''
    (sheet (at 48.26 161.29) (size 152.4 16.51)
      (stroke (width 0.254) (type solid)) (fill (color 0 0 0 0))
      (uuid "{d.uid(NAME+"sheet")}")
      (property "Sheetname" "05 - USB-C charging and service access"
        (at 48.26 160.02 0) (effects (font (size 1 1)) (justify left bottom)))
      (property "Sheetfile" "{service_path.name}"
        (at 48.26 179.07 0) (effects (font (size 1 1)) (hide yes)))
      (instances (project "Wing_Rev1" (path "/{d.uid("root")}" (page "6")))))
'''
    root = root.replace('(rev "1.2 - review")', '(rev "1.3 - review")', 1)
    root = root.replace('\n\t(sheet_instances', sheet + '\n\t(sheet_instances', 1)
    mcu = mcu_path.read_text(encoding="utf-8")
    for name, y in [("UART_TX", "118.11"), ("UART_RX", "120.65")]:
        mcu, count = re.subn(
            r'\(no_connect\s+\(at 97\.79 ' + re.escape(y) + r'\)\s+\(uuid "[^"]+"\)\s*\)',
            f'(global_label "{name}" (shape passive) (at 97.79 {y} 0)'
            f' (effects (font (size 1 1)) (justify right)) (uuid "{d.uid("rev13/"+name)}"))',
            mcu,
        )
        assert count == 1, name
    service = build()
    lib = lib_path.read_text(encoding="utf-8")
    symbol = re.search(r'(?m)^\(symbol "WingRev1:S_U1"[^\n]+', service)[0]
    assert '(symbol "S_U1"' not in lib
    lib = lib.rstrip()[:-1] + '\n' + symbol.replace('"WingRev1:S_U1"', '"S_U1"', 1) + '\n)\n'
    for path, data in [(service_path, service), (mcu_path, mcu), (root_path, root), (lib_path, lib)]:
        path.write_text(data, encoding="utf-8", newline="")


if __name__ == "__main__":
    prepare()

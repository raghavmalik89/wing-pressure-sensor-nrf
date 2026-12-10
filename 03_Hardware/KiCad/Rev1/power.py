"""Externally charged battery, current link, regulator, and ADC divider."""


def build(s):
    r = "Resistor_SMD:R_0603_1608Metric"
    c = "Capacitor_SMD:C_0805_2012Metric"
    jst = "Connector_JST:JST_SH_SM02B-SRSS-TB_1x02-1MP_P1.00mm_Horizontal"
    s.part("J2", "SM02B-SRSS-TB", jst, 54, 78,
           [("1", "BAT+", "passive", "VBAT"), ("2", "BAT-", "passive", "GND")],
           [("MP", "Anchor", "passive", None)])
    s.two("JP2", "0R AMMETER", r, 180, 78, "VBAT", "SYS_IN")
    s.part("U2", "MCP1700T-3002E/TT", "Package_TO_SOT_SMD:SOT-23", 242, 78,
           [("3", "VIN", "power_in", "SYS_IN"), ("1", "GND", "power_in", "GND")],
           [("2", "VOUT", "power_out", "VDD")])
    s.two("C3", "2.2u 16V", c, 242, 95, "SYS_IN", "GND")
    s.two("C4", "2.2u 16V", c, 242, 111, "VDD", "GND")
    s.two("R9", "1M 1%", r, 242, 127, "SYS_IN", "VBAT_ADC")
    s.two("R10", "1M 1%", r, 242, 143, "VBAT_ADC", "GND")

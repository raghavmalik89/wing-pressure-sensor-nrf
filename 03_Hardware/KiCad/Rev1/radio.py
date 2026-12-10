"""Nordic QFAA DC/DC, reference clocks, and two separate RF networks."""


def build(s):
    c = "Capacitor_SMD:C_0402_1005Metric"
    c6 = "Capacitor_SMD:C_0603_1608Metric"
    l = "Inductor_SMD:L_0402_1005Metric"
    g = "GND"
    pins = {
        1: ("DEC1", "passive", "DEC1"),
        2: ("P0.00/XL1", "passive", "XL1"),
        3: ("P0.01/XL2", "passive", "XL2"),
        4: ("P0.02/AIN0", "input", "VBAT_ADC"),
        5: ("P0.03/AIN1", "bidirectional", None),
        6: ("P0.04", "input", "BUTTON_N"),
        7: ("P0.05", "input", "ACC_INT"),
        8: ("P0.06", "bidirectional", "SDA"),
        9: ("P0.07", "bidirectional", "SCL"),
        10: ("P0.08", "input", "PRESS_INT"),
        14: ("P0.11", "output", "LED_N"),
        24: ("P0.21/nRESET", "input", "nRESET"),
        25: ("SWDCLK", "input", "SWCLK"),
        26: ("SWDIO", "bidirectional", "SWDIO"),
        30: ("ANT", "passive", "ANT_RF"),
        32: ("DEC2", "passive", None),
        33: ("DEC3", "passive", "DEC3"),
        34: ("XC1", "passive", "XC1"),
        35: ("XC2", "passive", "XC2"),
        37: ("P0.25", "bidirectional", g),
        38: ("P0.26", "bidirectional", g),
        44: ("NC", "no_connect", None),
        46: ("DEC4", "passive", "DEC4"),
        47: ("DCC", "passive", "DCC"),
    }
    for n in (13, 36, 48):
        pins[n] = ("VDD", "power_in", "VDD")
    for n in (31, 45, 49):
        pins[n] = ("VSS" if n < 49 else "EP", "power_in", g)
    for n,k in [(11,9),(12,10),*((n,n-3) for n in range(15,24)),
                *((n,n-5) for n in range(27,30)),*((n,n-12) for n in range(39,44))]:
        pins[n] = (f"P0.{k:02}", "bidirectional", None)
    p = [(str(n), *pins[n]) for n in range(1,50)]
    s.part("U4", "nRF52832-QFAA-R", "Package_DFN_QFN:QFN-48-1EP_6x6mm_P0.4mm_EP4.6x4.6mm",
           429, 85, p[:25], p[25:])
    for i,(ref,value,fp,a,b) in enumerate([
        ("C30","100n X7R",c,"VDD",g), ("C31","100n X7R",c,"VDD",g),
        ("C32","4.7u X5R",c6,"VDD",g), ("C33","100n X7R",c,"DEC1",g),
        ("C34","100p C0G",c,"DEC3",g), ("C35","1u X7R",c6,"DEC4",g),
        ("L1","10uH","Inductor_SMD:L_0603_1608Metric","DCC","DCDC_MID"),
        ("L2","15nH",l,"DCDC_MID","DEC4"),
        ("C36","12p C0G",c,"XC1",g), ("C37","12p C0G",c,"XC2",g),
        ("C38","12p C0G",c,"XL1",g), ("C39","12p C0G",c,"XL2",g),
        ("C40","0.8p C0G",c,"ANT_RF",g), ("L3","3.9nH",l,"ANT_RF","RF_50"),
        ("R30","0R RF LINK","Resistor_SMD:R_0402_1005Metric","RF_50","RF_TUNE_IN"),
        ("C41","1.0p C0G",c,"RF_TUNE_IN","RF_TEE"),
        ("L4","2.7nH",l,"RF_TEE",g), ("L5","3.9nH",l,"RF_TEE","ANT_FEED"),
    ]):
        s.two(ref,value,fp,322+57*(i%5),153+16*(i//5),a,b,ref in ("C38","C39"))
    s.part("Y1","32MHz CL8pF","Crystal:Crystal_SMD_2016-4Pin_2.0x1.6mm",322,223,
           [("1","X1","passive","XC1"),("2","Case","passive",g)],
           [("3","X2","passive","XC2"),("4","Case","passive",g)])
    s.two("Y2","32.768kHz CL9pF","Crystal:Crystal_SMD_3215-2Pin_3.2x1.5mm",
          379,223,"XL1","XL2",True)
    s.part("AE1","2450AT18A100E","RF_Antenna:Johanson_2450AT18x100",465,223,
           [("1","Feed","passive","ANT_FEED")],[("2","Anchor","passive",None)])

"""Drawing coordinates in 1.27 mm grid units. Pin numbers select existing nets."""


def rows(pins,start=0,step=2):
    return [(pin,start+step*i) for i,pin in enumerate(pins)]


def down(s,ref,y=None):
    x,p=s.pos(ref)
    s.terminal(ref,(x,y if y is not None else p+3))


def up(s,ref,y=None):
    x,p=s.pos(ref)
    s.terminal(ref,(x,y if y is not None else p-3))


def draw_power(s):
    P,W,T=s.place,s.wire,s.terminal
    s.text(16,13,"EXTERNALLY CHARGED BATTERY AND 3.0 V SUPPLY",1.72)
    s.text(16,21,"Use a verified protected pack. Disconnect at J2 before charging.",1.25)
    P("J2",31,48,box=(7,4,{"r":[(1,-2),(2,2)],"l":[("MP",0)]}))
    P("JP2",75,46,90)
    P("U2",151,46,fields=(151,37,False))
    P("C3",113,61)
    P("C4",181,61)
    P("R9",113,91)
    P("R10",113,116)
    W("J2.1","JP2.1")
    W((51,46),(51,40),net="VBAT")
    s.name_net("VBAT",(51,40),180)
    T("J2.2",(46,50),(46,56))
    W("JP2.2","U2.3",(113,46),"C3.1")
    W((100,46),(100,39),net="SYS_IN")
    s.name_net("SYS_IN",(100,39),180)
    W("U2.2",(181,46),"C4.1")
    s.name_net("VDD",(181,46))
    for ref in ("U2.1","C3.2","C4.2"):
        down(s,ref)
    s.text(16,78,"BATTERY VOLTAGE MONITOR",1.55)
    up(s,"R9.1")
    W("R9.2",(113,104),"R10.1")
    W((113,104),(135,104),net="VBAT_ADC")
    s.name_net("VBAT_ADC",(135,104),180)
    down(s,"R10.2")
    s.text(20,98,"The divider senses SYS_IN after JP2.",1.17)
    s.text(20,104,"ADC source resistance: 500 kOhm.",1.17)
    s.text(20,110,"Use 40 us acquisition. Validate on hardware.",1.17)
    s.text(20,135,"Open JP2 for current measurement or before injecting bench power with a pack connected.",1.15)
    for ref,y in [("FLG1",80),("FLG2",94),("FLG3",109)]:
        P(ref,191,y,box=(0,0,{"b":[(1,0)]}),fields=(195,y-1,True))
        down(s,ref+".1")


def draw_radio(s):
    P,W,T=s.place,s.wire,s.terminal
    s.text(16,13,"nRF52832-QFAA | CONTROLLER, CLOCKS AND RF",1.72)
    used=(4,5,6,7,8,9,10,14,24,25,26)
    right=[(34,-30),(35,-24),(2,-12),(3,-6),(30,12),(31,23),(1,31),(33,37),(32,42)]
    top=[(47,-8),(46,-1),(13,4),(36,7),(48,10)]
    bottom=[(37,-9),(38,-5),(45,0),(49,4)]
    assigned=set(used)|{n for n,_ in right+top+bottom}
    nc=sorted(set(range(1,50))-assigned)
    left=rows(used,-38)+rows(nc,-14)
    P("U4",92,79,box=(13,44,{"l":left,"r":right,"t":top,"b":bottom}),
      fields=(67,33,False))
    s.text(17,20,"Internal DC/DC",1.42)
    for ref,x in (("L1",50),("L2",69)):
        P(ref,x,23,90)
    P("C35",88,23)
    W("U4.47",(84,16),(39,16),(39,23),"L1.1")
    W("L1.2","L2.1")
    W("L2.2",(82,23),(82,28),(91,28),"U4.46")
    W("C35.1",(88,15),(82,15),(82,23))
    down(s,"C35.2",30)
    for ref,x in (("C30",118),("C31",136),("C32",154)):
        P(ref,x,23)
        W(ref+".1",(x,16),(99,16),net="VDD")
        down(s,ref+".2",29)
    for n in (13,36,48):
        x,y=s.pos(f"U4.{n}")
        W(f"U4.{n}",(x,16),(99,16))
    s.name_net("VDD",(154,16))
    for n,_ in bottom:
        x,_=s.pos(f"U4.{n}")
        W(f"U4.{n}",(x,128),(92,128))
    s.name_net("GND",(92,128))
    s.text(123,39,"32 MHz reference",1.42)
    s.text(184,66,"32.768 kHz option (DNP)",1.35)
    for ref,y,cap_a,cap_b,pin_a,pin_b,pin_right in [
        ("Y1",52,"C36","C37","U4.34","U4.35","3"),
        ("Y2",70,"C38","C39","U4.2","U4.3","2"),
    ]:
        P(ref,151,y)
        P(cap_a,137,y+8)
        P(cap_b,174,y+8)
        xa,ya=s.pos(pin_a)
        xb,yb=s.pos(pin_b)
        W(pin_a,(137,ya),(137,y),ref+".1")
        W(cap_a+".1",(137,y))
        W(pin_b,(120,yb),(120,y+3),(162,y+3),(162,y),ref+"."+pin_right)
        W((162,y),(174,y),cap_b+".1")
        down(s,cap_a+".2",y+13)
        down(s,cap_b+".2",y+13)
        if ref=="Y1":
            W("Y1.2","Y1.4",(151,58))
            s.name_net("GND",(151,58))
    s.text(193,103,"50 ohm feed and antenna match",1.30)
    for ref,x,y,rot in [
        ("C40",118,100,0),("L3",130,91,90),("R30",150,91,90),
        ("C41",171,91,90),("L4",182,101,0),("L5",193,91,90),
        ("C33",133,115,0),("C34",161,121,0),
    ]:
        P(ref,x,y,rot)
    P("AE1",213,91,box=(5,3,{"l":[(1,0)],"b":[(2,1)]}))
    W("U4.30","L3.1",(118,91),"C40.1")
    W("L3.2","R30.1")
    W("R30.2","C41.1")
    W((157,91),(157,95),net="RF_TUNE_IN")
    s.name_net("RF_TUNE_IN",(157,95),180)
    W("C41.2","L5.1",(182,91),"L4.1")
    W("L5.2","AE1.1")
    W("U4.31",(118,102),(118,105))
    W("C40.2",(118,105))
    s.name_net("GND",(118,105))
    down(s,"L4.2",110)
    for n,ref in [(1,"C33"),(33,"C34")]:
        x,y=s.pos(ref+".1")
        p,py=s.pos(f"U4.{n}")
        W(f"U4.{n}",(p+5,py),(p+5,y),(x,y),ref+".1")
        down(s,ref+".2")
    s.text(22,135,"RF: keep C40 return through VSS pin 31.",1.16)
    s.text(22,140,"Probe antenna-side R30 land. Place TP17 next to R30. No RF stub.",1.16)
    s.text(22,145,"Erratum 138: P0.25 and P0.26 are grounded. Reserve both in firmware.",1.16)


def draw_sensors(s):
    P,W,T=s.place,s.wire,s.terminal
    s.text(16,13,"PRESSURE SENSOR AND ACCELEROMETER | I2C",1.72)
    s.text(17,23,"Pressure and I/O rails",1.35)
    P("U5",101,60,box=(10,11,{"l":[(2,-4),(4,2)],"t":[(1,-5),(6,0),(10,5)],
                              "r":[(7,0)],"b":[(3,-6),(5,-3),(8,3),(9,6)]}),fields=(83,47,False))
    for n,cap,res,x,near in [("1","C51","R54",46,96),("10","C50","R52",149,106)]:
        P(cap,x,43)
        P(res,x,30)
        up(s,res+".1")
        W(res+".2",cap+".1",(x,36),(near,36),"U5."+n)
        if n=="1":
            W((96,46),(101,46),"U5.6",net="PRESS_IOV")
        down(s,cap+".2")
    for n in ("3","5","8","9"):
        x,y=s.pos("U5."+n)
        W("U5."+n,(x,78),(101,78))
    s.name_net("GND",(101,78))
    for ref,x in [("FLG4",126),("FLG5",73)]:
        P(ref,x,29,box=(0,0,{"b":[(1,0)]}),fields=(x+5,27,True))
        W(ref+".1",(x,36))
    s.text(17,83,"Shared bus pull-ups",1.36)
    for ref,x in (("R50",29),("R51",48)):
        P(ref,x,97)
        up(s,ref+".1")
        down(s,ref+".2",104)
    s.text(72,84,"Motion wake-up and local bypass",1.36)
    P("U6",107,116,box=(11,10,{"l":[(1,-5),(4,-1)],"t":[(2,-8),(3,-4),(9,4),(10,8)],
                               "b":[(5,-8),(6,-4),(7,0),(8,4)],"r":[(11,-3),(12,3)]}),fields=(83,101,False))
    for n in ("2","3","9","10"):
        x,y=s.pos("U6."+n)
        W("U6."+n,(x,95),(144,95))
    for ref,x in [("C52",144),("C53",165),("C54",188)]:
        P(ref,x,115)
        W(ref+".1",(x,95),(144,95))
        down(s,ref+".2",125)
    s.name_net("VDD",(144,95))
    for n in ("6","7","8"):
        x,y=s.pos("U6."+n)
        W("U6."+n,(x,134),(107,134))
    s.name_net("GND",(107,134))


def draw_ui(s):
    P,W,T=s.place,s.wire,s.terminal
    s.text(16,13,"USER INTERFACE, PROGRAMMING AND TEST ACCESS",1.72)
    s.text(22,23,"Momentary button",1.40)
    P("SW1",45,39,fields=(45,31,False))
    T("SW1.2",(54,39),(54,44))
    s.text(100,23,"GPIO status indicator",1.40)
    P("R53",118,39,90)
    P("D3",143,39,180)
    W("R53.2","D3.2")
    T("R53.1",(108,39),(108,34))
    s.text(22,53,"SERIAL WIRE DEBUG (SWD) | ONE INLINE CLIP FOOTPRINT",1.42)
    P("J3",60,75,box=(12,12,{"l":rows(range(1,7),-6,3)}))
    s.text(83,67,"2.54 mm pitch. Confirm cable order before release.",1.15)
    s.text(83,72,"Use exposed ENIG lands without paste. Mark orientation.",1.15)
    s.text(83,77,"Verify tip contact, edge offset and clearance on both sides.",1.15)
    for label,y,refs in [("Power and bench",92,(6,7,8)),
                         ("Sensor bus and interrupts",112,(10,11,12,13))]:
        s.text(22,y,label,1.42)
        for i,n in enumerate(refs):
            x=35+35*i
            P(f"TP{n}",x,y+10,fields=(x,y+4,False))
            down(s,f"TP{n}.1",y+14)
    P("TP17",177,102,fields=(177,96,False))
    down(s,"TP17.1",106)
    s.text(162,113,"RF signal: R30 antenna-side land.",1.15)
    for ref,x in [("H1",24),("H2",65)]:
        P(ref,x,151,box=(0,0,{}),fields=(x+4,149,True))
    s.text(22,135,"For bench power, remove the pack or open JP2.",1.16)
    s.text(22,141,"PCB artwork: reserve revision text and a serial number area.",1.16)

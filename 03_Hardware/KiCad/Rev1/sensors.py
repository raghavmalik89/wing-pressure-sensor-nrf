"""Pressure, motion, controls, and probe access."""


def build(s):
    g, v = "GND", "VDD"
    c, r = "Capacitor_SMD:C_0603_1608Metric", "Resistor_SMD:R_0603_1608Metric"
    def device(ref, name, fp, x, y, pins, split):
        entries = [(str(i),*pin) for i,pin in enumerate(pins,1)]
        s.part(ref,name,fp,x,y,entries[:split],entries[split:])
    device("U5","BMP581 (stock marking TBD)","",56,222,[
        ("VDDIO","power_in","PRESS_IOV"), ("SCK","input","SCL"),
        ("VSS","power_in",g), ("SDI","bidirectional","SDA"),
        ("SDO","input",g), ("CSB","input","PRESS_IOV"), ("INT","output","PRESS_INT"),
        ("VSS","power_in",g), ("VSS","power_in",g), ("VDD","power_in","PRESS_V")],5)
    device("U6","LIS2DW12TR","Package_LGA:LGA-12_2x2mm_P0.5mm",165,222,[
        ("SCL","input","SCL"), ("CS","input",v), ("SA0","input",v),
        ("SDA","bidirectional","SDA"), ("NC","no_connect",None),
        ("GND","power_in",g), ("RES","passive",g), ("GND","power_in",g),
        ("VDD","power_in",v), ("VDDIO","power_in",v),
        ("INT2","bidirectional",None), ("INT1","output","ACC_INT")],6)
    for i,(ref,val,fp,a,b) in enumerate([
        ("R50","4.7k",r,v,"SDA"), ("R51","4.7k",r,v,"SCL"),
        ("R52","10R",r,v,"PRESS_V"), ("C50","100n X7R",c,"PRESS_V",g),
        ("C51","100n X7R",c,"PRESS_IOV",g), ("C52","100n X7R",c,v,g),
        ("C53","10u X5R","Capacitor_SMD:C_0805_2012Metric",v,g),
        ("C54","100n X7R",c,v,g), ("R53","1.5k",r,v,"LED_A"),
        ("D3","Green LED","LED_SMD:LED_0603_1608Metric","LED_N","LED_A"),
        ("SW1","Tactile 3 x 4 x 2 mm","","BUTTON_N",g), ("R54","10R",r,v,"PRESS_IOV"),
    ]):
        s.two(ref,val,fp,53+59*(i%4),259+16*(i//4),a,b)
    pad = "TestPoint:TestPoint_Pad_D1.0mm"
    s.part("J3","SWD clip lands (provisional)","WingRev1:Pogo_1x06_P2.54mm_Provisional",75,309,
           [(str(i),name,"passive",net) for i,(name,net) in enumerate([
               ("VTref / TP1",v),("GND / TP2",g),("SWDIO / TP3","SWDIO"),
               ("SWCLK / TP4","SWCLK"),("RESET / TP5","nRESET"),("GND","GND"),
           ],1)],[])
    for i,name,net in [
        (6,"Bench input","SYS_IN"),(7,"Bench ground",g),(8,"Battery","VBAT"),
        (10,"Bus data","SDA"),(11,"Bus clock","SCL"),(12,"Motion","ACC_INT"),
        (13,"Pressure IRQ","PRESS_INT"),(17,"RF probe ground",g),
    ]:
        s.part("TP"+str(i),name,pad,50+55*((i-1)%5),310+16*((i-1)//5),
               [("1","~","passive",net)],[])
    for i,net in enumerate([g,"VBAT","SYS_IN","PRESS_V","PRESS_IOV"]):
        s.part("FLG"+str(i+1),"Supply flag","",325+51*i,285,
               [("1","~","power_out",net)],[])
    for i in range(2):
        s.part("H"+str(i+1),"2.2mm NPTH","MountingHole:MountingHole_2.2mm_M2",335+62*i,325,[],[])

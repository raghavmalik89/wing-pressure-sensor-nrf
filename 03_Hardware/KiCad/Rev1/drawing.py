"""Deterministic KiCad presentation; electrical data stays in the block builders."""
import re
from collections import Counter, defaultdict
from functools import lru_cache
from pathlib import Path

from capture import BASE, BOARD_FEATURES, LIB, ROOT, effects, prop, q, uid

STOCK = Path("C:/Program Files/KiCad/10.0/share/kicad/symbols")
FILES = ("01_Power", "02_MCU_RF", "03_Sensors", "04_UI_Test")
TITLES = ("Battery power and monitoring", "MCU, clocks and RF",
          "Pressure sensor and accelerometer", "User interface, programming and test")


def at(p):
    return " ".join(f"{v*1.27:.4f}" for v in p)


@lru_cache(None)
def stock(lib_id):
    lib, name = lib_id.split(":")
    data = (STOCK/(lib+".kicad_sym")).read_text(encoding="utf-8")
    body = re.search(r'(?ms)^\t\(symbol "'+name+r'"\s.*?^\t\)',data)[0].strip()
    body = body.replace(f'(symbol "{name}"', f'(symbol "{lib_id}"', 1)
    pins = {}
    for x,y,ang,num in re.findall(
        r'(?s)\(pin \w+ \w+\s+\(at ([^ ]+) ([^ ]+) (\d+)\).*?\(number "([^"]+)"',body
    ):
        pins[num]=(round(float(x)/1.27),-round(float(y)/1.27),int(ang))
    return body,pins


def header(name, title):
    return (f'(kicad_sch (version 20250114)(generator "eeschema")(uuid {uid(name)})'
            f'(paper "A4")(title_block(title {q(title)})(rev "1 - review")(date "2026-12-03"))')


class Sheet:
    def __init__(self, idx, parts, common, lib):
        self.name=FILES[idx]
        self.path=f'/{uid("root")}/{uid(self.name+"sheet")}'
        self.idx=idx
        self.parts=parts
        self.common=common
        self.lib=lib
        self.page=[]
        self.cache={}
        self.pins={}
        self.used=set()
        self.wires=defaultdict(list)
        self.named=set()
        self.anchors=defaultdict(set)
        self.count=0

    def ident(self):
        self.count+=1
        return uid(f"{self.name}/{self.count}")

    def text(self,x,y,val,size=1.25):
        self.page.append(f'(text {q(val)} (at {at((x,y))} 0)'
                         f'{effects(size,"(justify left)")}(uuid {self.ident()}))')

    def symbol(self,ref,val,fp,p,rot,lib_id,fields,bom,board,dnp):
        fx,fy,align=fields
        ex=effects(1.20, "(justify left)" if align else "")
        xya=at((fx,fy))
        xyv=at((fx,fy+1.55))
        shown=not ref.startswith("#")
        text_angle=rot%180
        self.page.append(f'(symbol(lib_id {q(lib_id)})(at {at(p)} {rot})(unit 1)'
                         f'(in_bom {bom})(on_board {board})(dnp {"yes" if dnp else "no"})(uuid {uid(ref)})'
                         f'(property "Reference" {q(ref)} (at {xya} {text_angle})'
                         + (ex if shown else effects(1.20,"(hide yes)")) + ')'
                         f'(property "Value" {q(val)} (at {xyv} {text_angle})'
                         + (ex if shown or val=="VDD" else effects(1.20,"(hide yes)")) + ')'
                         +prop("Footprint",fp,0,0,True)
                         +f'(instances(project "{BASE}"(path "{self.path}"(reference {q(ref)})(unit 1)))))')

    def place(self,ref,x,y,rot=0,*,box=None,shape=None,fields=None):
        _,val,fp,_,_,left,right,dnp,two=self.parts[ref]
        info={n:(name,typ,net) for n,name,typ,net in left+right}
        bom="no" if ref in BOARD_FEATURES or ref.startswith(("FLG","TP","H")) else "yes"
        board="no" if ref.startswith("FLG") else "yes"
        sym = ("Device:R" if ref.startswith(("R","JP")) else
               "Device:C" if ref.startswith("C") else "Device:L" if ref.startswith("L") else
               "Device:LED" if ref=="D3" else
               "Switch:SW_Push" if ref=="SW1" else "Device:Crystal_GND24" if ref=="Y1" else
               "Device:Crystal" if ref=="Y2" else "Connector:TestPoint" if ref.startswith("TP") else
               "Regulator_Linear:MCP1700x-300xxTT" if ref=="U2" else None)
        sym = shape or sym
        if sym:
            self.cache[sym],pinpos=stock(sym)
            assert set(pinpos)==set(info), ref
            if fields is None:
                vertical=(sym in ("Device:R","Device:C","Device:L")) == (rot%180==0)
                fields=(x+4,y-0.8,True) if vertical and not ref.startswith("TP") else (x,y-5.5,False)
        else:
            sym=f"{LIB}:S_{ref}"
            key=sym.split(":")[1]
            w,h,edges=box
            drawing=[]
            pinpos={}
            for side,seq in edges.items():
                for n,offset in seq:
                    n=str(n)
                    name,typ,_=info[n]
                    px,py,ang={"l":(-w-2,offset,0),"r":(w+2,offset,180),
                               "t":(offset,-h-2,270),"b":(offset,h+2,90)}[side]
                    pinpos[n]=(px,py,ang)
                    drawing.append(f'(pin {typ} line (at {at((px,-py))} {ang})(length 2.54)'
                                   f'(name {q(name)} {effects(1.00)})(number {q(n)} {effects(.95)}))')
            assert set(pinpos)==set(info), ref
            rect=(f'(rectangle(start {at((-w,h))})(end {at((w,-h))})'
                  '(stroke(width 0.254)(type default))(fill(type background)))')
            if ref.startswith("FLG"):
                rect='(polyline(pts(xy 0 0)(xy 0 1.27)(xy -1.27 2.032)(xy 0 2.794)(xy 1.27 2.032)(xy 0 1.27))(stroke(width 0.254)(type default))(fill(type none)))'
            if ref.startswith("H"):
                rect='(circle(center 0 0)(radius 1.27)(stroke(width 0.254)(type default))(fill(type none)))'
            body=(f'(pin_names(offset 0.6))(in_bom {bom})(on_board {board})'
                  +prop("Reference",re.match("[A-Z]+",ref)[0],0,0)
                  +prop("Value",val,0,0)+prop("Footprint",fp,0,0,True)
                  +f'(symbol "{key}_0_1"{rect})(symbol "{key}_1_1"{"".join(drawing)}))')
            self.lib[key]=f'(symbol "{key}"'+body
            self.cache[sym]=f'(symbol "{sym}"'+body
            fields=fields or (x,y-h-5,False)
        self.symbol(ref,val,fp,(x,y),rot,sym,fields,bom,board,dnp)
        for n,(px,py,ang) in pinpos.items():
            for _ in range(rot//90):
                px,py=py,-px
            self.pins[f"{ref}.{n}"]=((x+px,y+py),(ang+rot)%360,info[n][2])

    def pos(self,p):
        return self.pins[p][0] if isinstance(p,str) else p

    def wire(self,*points,net=None):
        for p in points:
            if isinstance(p,str):
                pin_net=self.pins[p][2]
                if net is None:
                    net=pin_net
                if net is None or pin_net!=net:
                    raise ValueError((self.name,p,pin_net,net))
                self.used.add(p)
        assert net is not None, points
        coords=list(map(self.pos,points))
        for a,b in zip(coords,coords[1:]):
            if a!=b:
                assert a[0]==b[0] or a[1]==b[1], (self.name,points,a,b)
                self.wires[net].append(tuple(sorted((a,b))))

    def name_net(self,net,p,direction=0,scope=None):
        scope = scope or ("global" if net in self.common else "local")
        ident=self.ident()
        if net in {"VDD","GND"}:
            sym="power:"+net
            self.cache[sym]=stock(sym)[0]
            self.symbol("#PWR"+str(self.idx+1)+f"{self.count:03}",net,"",p,0,sym,
                        (p[0],p[1]-6,False),"no","no",False)
        else:
            reverse=direction==180
            if scope=="global":
                self.page.append(f'(global_label {q(net)} (shape passive)(at {at(p)} {direction})'
                                 f'{effects(1.08,"(justify "+("left" if reverse else "right")+")")}'
                                 f'(uuid {ident}))')
            else:
                self.page.append(f'(label {q(net)}(at {at(p)} {direction})'
                                 f'{effects(1.00,"(justify "+("right" if reverse else "left")+" bottom)")}(uuid {ident}))')
        self.named.add(net)
        self.anchors[net].add(p)

    def terminal(self,pin,*points,direction=None):
        p,ang,net=self.pins[pin]
        if not points:
            dx,dy={0:(-4,0),180:(4,0),90:(0,4),270:(0,-4)}[ang]
            points=((p[0]+dx,p[1]+dy),)
        self.wire(pin,*points)
        self.name_net(net,points[-1],direction if direction is not None else (180 if points[-1][0]>p[0] else 0))

    def finish(self):
        for pin,(p,ang,net) in self.pins.items():
            if net is None:
                self.page.append(f'(no_connect(at {at(p)})(uuid {self.ident()}))')
            elif pin not in self.used:
                self.terminal(pin)
        for net,lines in self.wires.items():
            endpoints={p for seg in lines for p in seg}|self.anchors[net]
            segments=set()
            for a,b in lines:
                pts=sorted(p for p in endpoints if a<=p<=b and
                           (p[0]==a[0] if a[0]==b[0] else p[1]==a[1]))
                segments.update(zip(pts,pts[1:]))
            degrees=Counter(p for seg in segments for p in seg)
            for a,b in sorted(segments):
                self.page.append(f'(wire(pts(xy {at(a)})(xy {at(b)}))(stroke(width 0)(type default))(uuid {self.ident()}))')
            for p,degree in sorted(degrees.items()):
                if degree>=3:
                    self.page.append(f'(junction(at {at(p)})(diameter 0)(color 0 0 0 0)(uuid {self.ident()}))')
            if net not in self.named:
                horizontal=[(a,b) for a,b in segments if a[1]==b[1]]
                a,b=max(horizontal or list(segments),key=lambda seg: max(abs(a-b) for a,b in zip(*seg)))
                self.name_net(net,a,scope="local")
        return header(self.name,f"{self.idx+1:02} - {TITLES[self.idx]}") + (
            "\n(lib_symbols\n"+"\n".join(self.cache.values())+")\n"+"\n".join(self.page)+"\n)\n")


def build(circuit):
    from frozen_design import check_output_directory
    check_output_directory(ROOT)
    from sheet_layout import draw_power, draw_radio, draw_sensors, draw_ui
    parts={p[0]:p for p in circuit.ordered_parts()}
    taken=set()
    lib={}
    common={"VDD","GND","VBAT","SYS_IN","VBAT_ADC",
            "SDA","SCL","ACC_INT","PRESS_INT","SWDIO","SWCLK",
            "nRESET","LED_N","BUTTON_N"}
    index=[header("root","Wing pressure sensor - drawing index"),"(lib_symbols)"]
    for i,draw in enumerate((draw_power,draw_radio,draw_sensors,draw_ui)):
        page=Sheet(i,parts,common,lib)
        draw(page)
        refs={pin.split(".")[0] for pin in page.pins}
        refs.update(re.findall(r'\(reference "(H[12])"\)',"".join(page.page)))
        assert not taken&refs
        taken.update(refs)
        (ROOT/(page.name+".kicad_sch")).write_text(page.finish(),encoding="utf-8")
        y=30+25*i
        index.append(f'(sheet (at {at((38,y))})(size {at((120,13))})'
                     f'(stroke(width 0.254)(type default))(fill(color 0 0 0 0))'
                     f'(uuid {uid(page.name+"sheet")})'
                     +prop("Sheetname",f"{i+1:02} - {TITLES[i]}",125,1.27*y-2)
                     +prop("Sheetfile",page.name+".kicad_sch",125,1.27*(y+15),True)
                     +f'(instances(project "{BASE}"(path "/{uid("root")}"(page "{i+2}")))))')
    assert taken==set(parts),set(parts)-taken
    index.append('(text "External charging only. Disconnect the battery pack before charging." '
                 '(at 125 174 0)(effects(font(size 1.4 1.4)))(uuid '+uid("root note")+'))')
    index.append('(sheet_instances(path "/"(page "1"))))')
    (ROOT/(BASE+".kicad_sch")).write_text("\n".join(index)+"\n",encoding="utf-8")
    (ROOT/(LIB+".kicad_sym")).write_text('(kicad_symbol_lib(version 20241209)(generator "kicad_symbol_editor")\n'
                                       +"\n".join(lib.values())+")\n",encoding="utf-8")
    (ROOT/"sym-lib-table").write_text(
        f'(sym_lib_table\n (version 7)\n (lib (name "{LIB}") (type "KiCad") '
        f'(uri "${{KIPRJMOD}}/{LIB}.kicad_sym") (options "") (descr "Rev 1 review symbols"))\n)\n',
        encoding="utf-8")

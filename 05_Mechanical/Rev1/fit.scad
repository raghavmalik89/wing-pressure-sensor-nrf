// Dimensions in mm. X=0 is the board nose. PCB Y maps to CAD Y by subtracting 12.5.
pcb_l = 60;
pcb_w = 25;
pcb_t = 0.8;
pcb_r = 3;
bat_l = 35;
bat_w = 22;
bat_h = 8;
case_l = 68;
case_w = 29;
case_h = 19.5;
wall = 1.3;
bat_x = 24.5;
bat_z = 1.5;
pcb_z = 13.5;
boss_x = 14.5;
boss_y = 9.5;
boss_r = 2.2;
h3_x = 47.025;
h3_y = -0.025;
h3_d = 2.2;
h3_reserve_r = 2.2;
switch_x = 38.825;
switch_y = -0.1;
nose_l = 12;
top_h = 3.5;
insulation_t = 0.2;
jaw_x = 28.5; // SWD jaw release. UART uses separate probes after pack removal.
jaw_l = 17.7;
jaw_depth = 5.2;
cable_box = [36.75,5.275,8.4,5.2]; // X, Y, length, width. Top plug and cable reserve.
cable_h = 3.4;
usb_x = 55.9;
usb_y = -5.6;
usb_h = 3.5;
inlet_x = 23.5;
inlet_y = 9.275;
hatch_x = 24.2;
hatch_l = 36.2;
hatch_w = 22.8;
view = "assembly"; // "board", "battery", "base", "lid", "hatch", or "assembly"
service_open = false; // Remove the battery, lid and hatch; show the side access proposal.
charger_fitted = true; // Show the provisional USB-C body and rear plug opening.
seam_z = 15.8;
$fn = 48;

module round_plate(length, width, height, r) {
    hull()
        for (x=[r,length-r], y=[-width/2+r,width/2-r])
            translate([x,y,0]) cylinder(h=height,r=r);
}
module board() {
    difference() {
        round_plate(pcb_l,pcb_w,pcb_t,pcb_r);
        for (y=[-boss_y,boss_y])
            translate([boss_x,y,-0.1]) cylinder(h=pcb_t+0.2,d=2.2);
        translate([h3_x,h3_y,-0.1]) cylinder(h=pcb_t+0.2,d=h3_d);
    }
}
module battery() {
    translate([0,-bat_w/2,0]) cube([bat_l,bat_w,bat_h]);
}
module shell() {
    translate([-2,0,0]) difference() {
        round_plate(case_l,case_w,case_h,6);
        translate([wall,0,wall])
            round_plate(case_l-2*wall,case_w-2*wall,case_h-2*wall,6-wall);
        // Side-facing vent above a plenum. Final baffle and seal are not modelled.
        translate([inlet_x,inlet_y,case_h-2.1]) rotate([-90,0,0])
            cylinder(h=case_w/2-inlet_y+0.2,d=1.4);
        translate([switch_x,switch_y,case_h-wall-0.1]) cylinder(h=wall+1,d=4.8);
        translate([40.1,-3.8,case_h-wall-0.1]) cylinder(h=wall+1,d=2);
        // Rough plug-access pocket. Check against the actual overmold before printing.
        if (charger_fitted)
            translate([usb_x+3.4,usb_y-5.7,pcb_z+pcb_t-0.4])
                cube([case_l-usb_x,11.4,usb_h+0.8]);
    }
}
module base() {
    difference() {
        intersection() {
            shell();
            translate([-3,-case_w/2,0]) cube([case_l+3,case_w,seam_z]);
        }
        translate([hatch_x,-hatch_w/2,-0.1]) cube([hatch_l,hatch_w,wall+0.2]);
        if (service_open)
            translate([jaw_x,-case_w/2-0.1,1.2])
                cube([jaw_l,case_w/2-pcb_w/2+jaw_depth+0.1,pcb_z+2-1.2]);
    }
    for (y=[-boss_y,boss_y])
        translate([boss_x,y,wall-.02]) difference() {
            cylinder(h=pcb_z-wall+.02,r=boss_r);
            translate([0,0,pcb_z-wall-3]) cylinder(h=3.1,d=1.6);
        }
}
module top_body(x,y,l,w,h) {
    translate([x-l/2,y-w/2,pcb_z+pcb_t]) cube([l,w,h]);
}
// Envelope only. Retention, finger access and lead clearance need a fit test.
module hatch() {
    translate([hatch_x+0.2,-hatch_w/2+0.2,0])
        cube([hatch_l-0.4,hatch_w-0.4,wall]);
}
module lid() {
    intersection() {
        shell();
        translate([-3,-case_w/2,seam_z+.02]) cube([case_l+3,case_w,case_h]);
    }
}
assert(bat_x >= nose_l);
assert(boss_x-boss_r >= nose_l && boss_x+boss_r <= bat_x);
assert(pcb_z+pcb_t+top_h <= case_h-wall);
assert(bat_x+bat_l <= -2+case_l-wall);
assert(bat_z+bat_h+insulation_t < pcb_z);
assert(pcb_z+pcb_t+cable_h <= case_h-wall);
assert(hatch_x>boss_x+boss_r && hatch_x<=bat_x);
assert(hatch_x+hatch_l>=bat_x+bat_l && hatch_w>bat_w);
assert(jaw_x>boss_x+boss_r && jaw_x+jaw_l<pcb_l-pcb_r);
assert(h3_x+h3_reserve_r < pcb_l);
if (view=="board") board();
if (view=="battery") battery();
if (view=="base") base();
if (view=="lid") lid();
if (view=="hatch") hatch();
if (view=="assembly") {
    color("slategray") base();
    color("green") translate([0,0,pcb_z]) board();
    if (!service_open) {
        color("slategray") hatch();
        color([.3,.4,.5,.3]) lid();
        color("gold") translate([bat_x,0,bat_z]) battery();
        color("white") translate([bat_x,-bat_w/2,bat_z+bat_h])
            cube([bat_l,bat_w,insulation_t]);
    }
    if (service_open)
        color([.2,.5,.8,.35]) translate([jaw_x,-case_w/2-0.1,1.2])
            cube([jaw_l,case_w/2-pcb_w/2+jaw_depth+0.1,pcb_z+2-1.2]);
    color([.1,.3,.7,.35]) translate([0,-pcb_w/2,wall]) cube([nose_l,pcb_w,case_h-2*wall]);
    // Representative bodies and conservative height reserves. Use the assembly STEP for the other parts.
    color("silver") top_body(45.05,7.875,4.11,4.35,2.95);
    if (charger_fitted) color("silver") top_body(usb_x,usb_y,7.35,8.94,usb_h);
    color("black") top_body(20.775,-5.15,6,6,1);
    color("orange") top_body(switch_x,switch_y,3.5,3,2);
    // This envelope conflicts with the pack. It is not a base feature.
    color([1,0.2,0.1,.38]) translate([h3_x,h3_y,wall])
        cylinder(h=pcb_z-wall,r=h3_reserve_r);
    color([1,0.45,0.1,.55]) translate([h3_x,h3_y,pcb_z+pcb_t])
        cylinder(h=1.2,r=h3_reserve_r);
    color("gray") top_body(inlet_x,inlet_y,2,2,0.8);
    color("lime") top_body(40.1,-3.8,1.6,0.8,0.8);
    color([.2,.5,.8,.35])
        translate([cable_box[0],cable_box[1],pcb_z+pcb_t])
            cube([cable_box[2],cable_box[3],cable_h]);
}

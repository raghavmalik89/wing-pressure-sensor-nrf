// Units: mm. Select top, bottom, or assembly.
part = "assembly";
$fn=64;
module rr(s,r) {
  linear_extrude(height=s[2],center=true)
    hull() for (x=[r-s[0]/2,s[0]/2-r], y=[r-s[1]/2,s[1]/2-r])
      translate([x,y]) circle(r=r);
}
module top(){
difference(){
union(){
difference(){
translate([29.9,0,15.65]) rotate([0,0,0]) rr([64.2,35,8.1],6.0);
translate([29.9,0,14.65]) rotate([0,0,0]) rr([61,31.8,6.7],4.4);
}
translate([18,-15.2,11.6]) cylinder(h=6.65,r=2.23);
translate([18,15.2,11.6]) cylinder(h=6.65,r=2.23);
translate([52,-15.2,11.6]) cylinder(h=6.65,r=2.23);
translate([52,15.2,11.6]) cylinder(h=6.65,r=2.23);
translate([14.5,-9.5,13.8]) cylinder(h=4.45,r=2.23);
translate([14.5,9.5,13.8]) cylinder(h=4.45,r=2.23);
translate([35.825,-0.025,13.8]) cylinder(h=4.45,r=2.23);
translate([25.9,13.85,16.85]) cube([4.2,0.9,2.7],center=true);
}
translate([61,0,15.55]) rotate([90,0,90]) rr([10.6,4.8,5],0.8);
translate([62.05,0,15.55]) rotate([90,0,90]) rr([14.2,7.2,2],1.2);
translate([25.95,16.65,16.55]) cube([2.1,3.1,1.1],center=true);
translate([41.725,-0.025,17.85]) cylinder(h=2.05,r=1.8);
translate([58.2,-8.575,17.85]) cylinder(h=2.05,r=1.0);
translate([58.2,8.45,17.85]) cylinder(h=2.05,r=1.0);
translate([14.5,-9.5,13.55]) cylinder(h=3.77,r=0.84);
translate([14.5,9.5,13.55]) cylinder(h=3.77,r=0.84);
translate([35.825,-0.025,13.55]) cylinder(h=3.77,r=0.84);
translate([18,-15.2,11.4]) cylinder(h=5.55,r=0.84);
translate([18,15.2,11.4]) cylinder(h=5.55,r=0.84);
translate([52,-15.2,11.4]) cylinder(h=5.55,r=0.84);
translate([52,15.2,11.4]) cylinder(h=5.55,r=0.84);
}
}
module bottom(){
difference(){
union(){
difference(){
translate([29.9,0,5.8]) rotate([0,0,0]) rr([64.2,35,11.6],6.0);
translate([29.9,0,6.8]) rotate([0,0,0]) rr([61,31.8,10],4.4);
}
difference(){
translate([29.9,0,11.32]) rotate([0,0,0]) rr([64.2,35,0.56],6.0);
translate([29.9,0,11.345]) rotate([0,0,0]) rr([58.4,29.2,0.71],3.1);
}
difference(){
translate([29.9,0,12.05]) rotate([0,0,0]) rr([60.46,31.26,1.2],4.13);
translate([29.9,0,12.05]) rotate([0,0,0]) rr([58.4,29.2,1.3],3.1);
translate([18,-15.2,11.59]) cylinder(h=1.21,r=2.65);
translate([18,15.2,11.59]) cylinder(h=1.21,r=2.65);
translate([52,-15.2,11.59]) cylinder(h=1.21,r=2.65);
translate([52,15.2,11.59]) cylinder(h=1.21,r=2.65);
}
translate([40.7,-11.85,2.5]) cube([33.4,0.8,1.5],center=true);
translate([40.7,11.85,2.5]) cube([33.4,0.8,1.5],center=true);
translate([22.7,0,2.5]) cube([0.7,18,1.5],center=true);
translate([59.3,-1.5,2.5]) cube([0.7,15,1.5],center=true);
translate([18,-15.2,0]) cylinder(h=11.6,r=2.23);
translate([18,15.2,0]) cylinder(h=11.6,r=2.23);
translate([52,-15.2,0]) cylinder(h=11.6,r=2.23);
translate([52,15.2,0]) cylinder(h=11.6,r=2.23);
}
translate([18,-15.2,-1]) cylinder(h=12.9,r=1.25);
translate([18,-15.2,-1]) cylinder(h=2.85,r=2.03);
translate([18,15.2,-1]) cylinder(h=12.9,r=1.25);
translate([18,15.2,-1]) cylinder(h=2.85,r=2.03);
translate([52,-15.2,-1]) cylinder(h=12.9,r=1.25);
translate([52,-15.2,-1]) cylinder(h=2.85,r=2.03);
translate([52,15.2,-1]) cylinder(h=12.9,r=1.25);
translate([52,15.2,-1]) cylinder(h=2.85,r=2.03);
}
}
if(part=="top") translate([0,0,19.7]) rotate([180,0,0]) top();
if(part=="bottom") bottom();
if(part=="assembly") {
  color("silver") bottom();
  color("lightblue",.55) top();
  color("seagreen") translate([30,0,13.4]) rr([60,25,.8],3);
  color("gold",.8) translate([41,0,6.1]) cube([35,22,8],center=true);
}

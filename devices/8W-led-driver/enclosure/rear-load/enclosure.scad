// 8 W rear-loading prototype. Fixed datum at KiCad (101.605, 52.15).
// Negative Y points toward the wires. Dimensions are millimetres.
part = "shell"; // shell | cap | assembly | shell_assembled | cap_assembled
cap_splay = 0; // inward displacement at the cap hook, for fit checks
roof_thickness = 1.20;
$fn = 40;
eps = 0.02;

inner_x = 13.85;
outer_x = inner_x + 1.65;
// Only the rear edge moves when the PCB depth changes. Keep the front
// stop, pin grooves, screw ports and wire openings on the connector datum.
board_depth = 28.00;
board_rear = board_depth - 13.50;
front_y = -14.80;
front_wall = 1.10;
floor_z = 1.35;
pcb_z = floor_z + 2.30;
pcb_top = pcb_z + 1.60;
roof_z = pcb_z + 12.60;
top_z = roof_z + roof_thickness;
terminal_x = [-9.995,-4.995,0.005,5.005,10.005];
// The five-position terminal shares the 18 W terminal's wire-entry height.
wire_z = pcb_z + 3.90;
wire_d = 3.60;
// The 18 W connector model puts the screw axes 0.05 mm toward the
// wire-entry face from the through-hole pin row.
screw_y = -9.45 - 0.05;
screw_r = 2.00;

sticker_radius = 1.20;
sticker_depth = 0.30;
sticker_bevel = 0.42;

cap_y = board_rear + 0.40;
cap_end = cap_y + 2.10;
mouth_y = cap_end + 0.35;

// Fix the edge by the screws and use the shared rear-load setback at the back.
sticker_front = -5.30;
sticker_rear = mouth_y - 1.35;
sticker_size = [27, sticker_rear - sticker_front];
sticker_y = (sticker_front + sticker_rear)/2;
assert(sticker_front - sticker_bevel > screw_y + sqrt(2)*screw_r,
       "Sticker recess overlaps the screwdriver openings");

plate_half_x = inner_x - 0.22;
plate_bottom = floor_z + 0.25;
rail_stop_y = cap_y - 0.10;
cap_tip_y = cap_y - 18.15;
cap_arm_outer = plate_half_x;
cap_arm_inner = cap_arm_outer - 1.70;
// Keep the latch length and upper edge. Raise the bottom of the arms and
// buttons above the 2410 fuse wherever it passes under them during assembly.
button_y = cap_y - 13.30;
button_half = 3.45;
button_z = pcb_z + 12.00 - button_half;
button_bottom = button_z - button_half;
arm_bottom = button_bottom + 0.15;
button_x = outer_x + 0.25;
cap_print_face = pcb_z + 12.20;

module block(x0,x1,y0,y1,z0,z1) {
    translate([x0,y0,z0]) cube([x1-x0,y1-y0,z1-z0]);
}

module plan(points,z0,z1) {
    translate([0,0,z0]) linear_extrude(z1-z0) polygon(points);
}

module section(points,y0,y1) {
    translate([0,y1,0]) rotate([90,0,0])
        linear_extrude(y1-y0) polygon(points);
}

module side(points,x0,x1) {
    multmatrix([[0,0,1,x0],[1,0,0,0],[0,1,0,0],[0,0,0,1]])
        linear_extrude(x1-x0) polygon(points);
}

module silhouette(y0,y1) {
    section([[-outer_x+0.65,0],[outer_x-0.65,0],
             [outer_x,0.65],[outer_x,top_z-0.65],[outer_x-0.65,top_z],
             [-outer_x+0.65,top_z],[-outer_x,top_z-0.65],[-outer_x,0.65]],y0,y1);
}

module diamond(half,x0,x1,y=button_y,z=button_z) {
    side([[y-half,z],[y,z+half],[y+half,z],[y,z-half]],x0,x1);
}

module sticker_outline(extra) {
    hull() for (x=[-1,1], y=[-1,1])
        translate([x*(sticker_size[0]/2-sticker_radius),
                   y*(sticker_size[1]/2-sticker_radius)])
            circle(r=sticker_radius+extra);
}

module sticker_recess() {
    // The bevel rebuilds the roof at under 45 degrees in the print orientation.
    translate([0,sticker_y,top_z]) hull() {
        translate([0,0,-sticker_depth]) linear_extrude(eps) sticker_outline(0);
        translate([0,0,2*eps]) linear_extrude(eps) sticker_outline(sticker_bevel);
    }
}

module shell() {
    difference() {
        union() {
            difference() {
                silhouette(front_y,mouth_y);
                block(-inner_x,inner_x,front_y+front_wall,mouth_y+eps,floor_z,roof_z);
            }

            // A continuous front stop catches the FR-4 edge below the wire ports.
            block(-inner_x-eps,inner_x+eps,front_y+front_wall-eps,-13.63,
                  floor_z-eps,pcb_z+1.12);
            // Seat the terminal housing against a strip above the wire ports.
            block(-12.0,12.0,front_y+front_wall-eps,-13.50,
                  wire_z+wire_d/2+0.35,wire_z+wire_d/2+2.35);
            for (s=[-1,1]) scale([s,1,1]) {
                // The rail ends also stop the inset plate if the cap is pushed in.
                block(12.27,inner_x+eps,front_y+front_wall-eps,rail_stop_y,floor_z-eps,pcb_z);
                block(6.78,8.18,front_y+front_wall-eps,rail_stop_y,floor_z-eps,pcb_z);
            }
        }
        // Fingernail access behind the bottom edge of the inset plate.
        plan([[-2.4,cap_y-0.65],[2.4,cap_y-0.65],[4.5,mouth_y+eps],[-4.5,mouth_y+eps]],
             -eps,floor_z+eps);
        for (x=terminal_x) {
            // Allow 2.75 mm below the PCB for the lead tips during insertion.
            block(x-1.20,x+1.20,-10.51,mouth_y+eps,floor_z-0.45,floor_z+eps);
            translate([x,front_y-eps,wire_z]) rotate([-90,0,0])
                cylinder(d=wire_d,h=front_wall+2*eps);
            // Point the screw ports up in the front-face-down print orientation.
            translate([x,screw_y,roof_z-eps]) linear_extrude(top_z-roof_z+2*eps)
                polygon(concat([for (angle=[135:9:405])
                                    [screw_r*cos(angle),screw_r*sin(angle)]],
                               [[0,screw_r*sqrt(2)]]));
        }
        for (s=[-1,1]) scale([s,1,1])
            diamond(button_half+0.42,inner_x-eps,button_x+eps);
        sticker_recess();
    }
}

module cap_arm(travel) {
    k = travel/(cap_y-button_y);
    multmatrix([[1,k,0,-k*cap_y],[0,1,0,0],[0,0,1,0],[0,0,0,1]])
        union() {
            // Both spring beams start on the same print plane as the backplate.
            plan([[cap_arm_inner-1.25,cap_y+eps],[cap_arm_outer,cap_y+eps],
                  [cap_arm_outer,cap_tip_y],[cap_arm_inner,cap_tip_y],
                  [cap_arm_inner,cap_y-1.40]],arm_bottom,cap_print_face);
            intersection() {
                diamond(button_half,cap_arm_outer-eps,button_x);
                // Cam the leading edge inward on insertion. The rear flank
                // has full depth across the wall so it bears on the window.
                ramp_x = cap_arm_outer-eps;
                ramp_y = button_y-button_half;
                plan([[ramp_x,ramp_y],[button_x+eps,ramp_y+button_x+eps-ramp_x],
                      [button_x+eps,button_y+button_half+eps],
                      [ramp_x,button_y+button_half+eps]],button_bottom-eps,cap_print_face);
            }
        }
}

module cap(travel=cap_splay) {
    union() {
        // The backplate and tongue share the bed with the two arms.
        block(-plate_half_x,plate_half_x,cap_y,cap_end,plate_bottom,cap_print_face);
        block(-10.4,10.4,cap_y-1.18,cap_y+eps,cap_print_face-0.85,cap_print_face);
        for (s=[-1,1]) scale([s,1,1])
            cap_arm(travel);

        // A short rail behind Y1 leaves J1 clear. KiCad X = 106.405 to 108.905.
        // Overlap covers 0.42 mm latch play and 0.13 mm at the front stop.
        // Its sloping top supports the overhang in the cap print orientation.
        rail_y = board_rear - 0.70;
        side([[rail_y,pcb_top+0.24],[cap_y+eps,pcb_top+0.24],
              [cap_y+eps,pcb_top+3.80],[rail_y,pcb_top+2.20]],4.80,7.30);
        // Backstop shoulders register against the rear edge of the laminate.
        for (s=[-1,1]) scale([s,1,1])
            side([[cap_y+eps,pcb_top+0.05],[cap_y,pcb_top+0.05],
                  [board_rear+0.14,pcb_top-0.21],[board_rear+0.14,pcb_z+0.04],
                  [cap_y+eps,pcb_z+0.04]],5.70,13.20);
    }
}

if (part == "shell")
    translate([0,0,-front_y]) rotate([90,0,0]) shell();
else if (part == "cap")
    translate([0,0,cap_print_face]) rotate([0,180,0]) cap();
else if (part == "shell_assembled")
    shell();
else if (part == "cap_assembled")
    cap();
else if (part == "assembly") {
    shell();
    color("orange") cap();
}
else assert(false,str("Unknown part: ",part));

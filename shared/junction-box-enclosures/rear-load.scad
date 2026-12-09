// Rear-loading junction-box enclosure. All dimensions in millimetres.
// Device entry points supply the board, terminal and rear keeper dimensions.
part = "shell"; // shell | cap | assembly | shell_assembled | cap_assembled
cap_splay = 0;
$fn = 40;
eps = 0.02;

side_clearance = 0.30;
inner_x = board_half_x + side_clearance;
outer_x = inner_x + 1.55;
front_wall = 1.30;
cavity_front = min(board_front, terminal_front) - 0.40;
front_y = cavity_front - front_wall;
floor_z = 1.50;
pcb_z = floor_z + below_pcb;
pcb_top = pcb_z + 1.60;
roof_z = max(pcb_z + tallest_height + 0.35,
             is_undef(component_headroom) ? 0 : pcb_top + component_headroom);
terminal_roof_z = is_undef(terminal_roof) ? roof_z : pcb_z + tallest_height + terminal_roof[0];
top_z = roof_z + 1.80;
wire_z = pcb_z + wire_height;
terminal_pitch = min([for (i=[1:len(terminal_x)-1]) terminal_x[i]-terminal_x[i-1]]);
wire_opening_width = min(wire_d,terminal_pitch-1.00);
screw_opening_width = min(2*screw_r,terminal_pitch-0.70);
sticker_radius = 1.20;
sticker_depth = 0.30;
sticker_bevel = 0.42;

cap_y = board_rear + 0.40;
cap_end = cap_y + 2.10;
mouth_y = cap_end + 0.35;
plate_half_x = inner_x - 0.22;
plate_bottom = floor_z + 0.25;
rail_stop_y = cap_y - 0.10;
sticker_y = mouth_y - 1.35 - sticker_size[1]/2;
assert(sticker_y-sticker_size[1]/2-sticker_bevel > screw_y+sqrt(2)*screw_r,
       "Sticker recess overlaps the screwdriver openings");

button_y = 0.20;
button_z = roof_z - button_half - 0.60;
button_x = outer_x - button_face_inset;
cap_tip_y = button_y - button_half - 0.85;
cap_arm_outer = plate_half_x;
cap_arm_inner = cap_arm_outer - 1.70;
cap_print_face = roof_z - 0.55;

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
                block(-inner_x,inner_x,cavity_front,mouth_y+eps,floor_z,roof_z);
            }

            // A continuous front stop catches the FR-4 edge below the wire ports.
            block(-inner_x-eps,inner_x+eps,cavity_front-eps,board_front-0.14,
                  floor_z-eps,pcb_z+1.12);
            for (s=[-1,1]) scale([s,1,1]) {
                // The rail ends also stop the inset plate if the cap is pushed in.
                block(board_half_x-1.10,inner_x+eps,cavity_front-eps,rail_stop_y,
                      floor_z-eps,pcb_z);
            }
            // Support the terminal end between the rows swept by the pin tails.
            for (x=terminal_support_x)
                block(x-0.65,x+0.65,cavity_front-eps,board_front+5.50,floor_z-eps,pcb_z);
            if (terminal_roof_z < roof_z) {
                // Keep the terminal snug under a locally lowered roof. The
                // ramp eases the connector into place during rear insertion.
                ramp_end = terminal_roof[1] + roof_z-terminal_roof_z;
                side([[cavity_front-eps,terminal_roof_z],
                      [terminal_roof[1],terminal_roof_z],[ramp_end,roof_z],
                      [ramp_end,roof_z+eps],[cavity_front-eps,roof_z+eps]],
                     -inner_x-eps,inner_x+eps);
            }
        }
        // Fingernail access behind the bottom edge of the inset plate.
        plan([[-2.4,cap_y-0.65],[2.4,cap_y-0.65],[4.5,mouth_y+eps],[-4.5,mouth_y+eps]],
             -eps,floor_z+eps);
        for (x=terminal_x) {
            translate([x,front_y-eps,wire_z])
                scale([wire_opening_width/wire_d,1,1])
                    rotate([-90,0,0]) cylinder(d=wire_d,h=front_wall+2*eps);
            // Point the screw ports up in the front-face-down print orientation.
            translate([x,screw_y,terminal_roof_z-eps])
                scale([screw_opening_width/(2*screw_r),1,1])
                    linear_extrude(top_z-terminal_roof_z+2*eps)
                        polygon(concat([for (angle=[135:9:405])
                                            [screw_r*cos(angle),screw_r*sin(angle)]],
                                       [[0,screw_r*sqrt(2)]]));
        }
        for (s=[-1,1]) scale([s,1,1])
            diamond(button_half+0.27,inner_x-eps,outer_x+eps);
        sticker_recess();
    }
}

module cap_arm(travel,tip_relief) {
    k = travel/(cap_y-button_y);
    multmatrix([[1,k,0,-k*cap_y],[0,1,0,0],[0,0,1,0],[0,0,0,1]])
        union() {
            // Both spring beams start on the same print plane as the backplate.
            plan([[cap_arm_inner-1.25,cap_y+eps],[cap_arm_outer,cap_y+eps],
                  [cap_arm_outer,cap_tip_y],[cap_arm_inner+tip_relief,cap_tip_y],
                  [cap_arm_inner+tip_relief,button_y-0.80],
                  [cap_arm_inner,button_y+1.80],
                  [cap_arm_inner,cap_y-1.40]],
                 button_z-button_half+0.38,cap_print_face);
            intersection() {
                diamond(button_half,cap_arm_outer-eps,button_x);
                // Cam the leading edge inward on insertion. The rear flank
                // has full depth across the wall so it bears on the window.
                ramp_x = cap_arm_outer-eps;
                ramp_y = button_y-button_half;
                plan([[ramp_x,ramp_y],[button_x+eps,ramp_y+button_x+eps-ramp_x],
                      [button_x+eps,button_y+button_half+eps],
                      [ramp_x,button_y+button_half+eps]],button_z-button_half-eps,cap_print_face);
            }
        }
}

module cap_blank(travel) {
    union() {
        // The backplate and tongue share the bed with the two arms.
        block(-plate_half_x,plate_half_x,cap_y,cap_end,plate_bottom,cap_print_face);
        block(-10.4,10.4,cap_y-1.18,cap_y+eps,cap_print_face-0.85,cap_print_face);
        for (i=[0,1]) scale([2*i-1,1,1])
            cap_arm(travel,arm_tip_relief[i]);

        // Two pads overlap the rear FR-4 beside J1. The thick gussets run
        // into the cap, with their lower faces at a fixed PCB clearance.
        for (pad=rear_pads) {
            pad_y = board_rear-pad[0];
            side([[pad_y,pcb_top+0.24],[cap_y+eps,pcb_top+0.24],
                  [cap_y+eps,pcb_top+3.80],[pad_y,pcb_top+2.20]],pad[1],pad[2]);
        }
        // Backstop shoulders register against the rear edge of the laminate.
        for (s=[-1,1]) scale([s,1,1])
            side([[cap_y+eps,pcb_top+0.05],[cap_y,pcb_top+0.05],
                  [board_rear+0.14,pcb_top-0.21],[board_rear+0.14,pcb_z+0.04],
                  [cap_y+eps,pcb_z+0.04]],5.70,board_half_x-0.30);
    }
}

module cap(travel=cap_splay) {
    difference() {
        cap_blank(travel);
        // Keep the optional humidity sensor open to the rear. The slot closes
        // at 45 degrees when the cap prints with its U-shape against the bed.
        for (x=sensor_vent_x)
            translate([x,0,pcb_z+3.60])
                section([[-0.70,1.30],[0.70,1.30],[0.70,-0.65],
                         [0,-1.35],[-0.70,-0.65]],cap_y-eps,cap_end+eps);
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

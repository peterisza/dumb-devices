// Common screwless shell for the current junction-box boards.
// PCB centred in X/Y, wire entries at -Y. Print from the rear face.
part = "body";       // body | assembled | frame | right_clip | left_clip
retainer = "pcb";    // pcb | connector (8 W only)
spread = 0;          // prescribed toe displacement for fit checks
$fn = 64;
eps = 0.02;

variant = is_undef(device) ? "led-18w" : device;
assert(variant == "led-8w" || variant == "led-18w" ||
       variant == "contact-relay", str("Unknown device: ", variant));
id = variant == "led-8w" ? 0 : variant == "led-18w" ? 1 : 2;
board_half_x = [13.505, 15.50, 14.752][id];
board_front = [-13.497, -15.50, -13.85][id];
board_rear = [13.50, 15.50, 13.85][id];
terminal_face = [-13.45, -15.60, -13.90][id];
screw_x = [
    [-9.995, -4.995, 0.005, 5.005, 10.005],
    [-12.5, -7.5, -2.5, 2.5, 7.5, 12.5],
    [-12, -8.5, -5, -1.5, 2, 5.5, 9, 12.5]
][id];
screw_y = [-9.24, -11.70, -10.20][id];
screw_radius = [2.0, 2.0, 1.50][id];
screw_slot_shifts = [-0.14, 0.36];
right_knee = [-8.20, 3.05, -3.70][id];
left_knee = [-8.20, 3.05, -3.70][id];
// Ribs in front of and under the connector, between the swept lead columns.
stop_x = [[-7.5,7.5],[-9.4,9.4],[-6.75,7.25]][id];
stop_width = [2.60,1.35,1.65][id];

wall = 1.70;
floor_thickness = id == 0 ? 1.35 : wall;
roof_thickness = id == 0 ? 1.35 : wall;
corner_radius = 1.35;
board_z = [floor_thickness+2.60, 4.25, 4.25][id];
board_thickness = 1.60;
pocket_load = id == 0;
connector_retainer = pocket_load && retainer == "connector";
assert(retainer == "pcb" || connector_retainer);
inner_x = board_half_x + 0.55;
outer_x = inner_x + wall;
front_y = min(board_front, terminal_face) - 1.85;
rear_inner_y = board_rear + (pocket_load ? 0.16 : 0.32);
connector_rear_play = 0.09;
rear_y = rear_inner_y + wall;
roof_z = [board_z+14.55, 18.32, 16.70][id];

// The roof thickness is measured under the sticker. The rim is extra material.
label_radius = 1.05;
label_depth = 0.34;
label_width = [27, 30, 29][id];
label_bevel = label_depth + 0.10;
label_margin = 0.90;
label_front = screw_y + max(screw_slot_shifts) + screw_radius + label_margin + label_bevel;
label_rear = rear_y - label_margin - label_bevel;
label_size = [label_width + 0.50, label_rear - label_front];
label_y = (label_front + label_rear)/2;
height = roof_z + roof_thickness + label_depth;

stop_rise = 1.16;
stop_y = board_front - 0.13;
toe_z = board_z + board_thickness + 0.22;
root_z = toe_z + 9.65;
stem_x = inner_x + 0.17;
toe_overlap = [0.80,0.80,0.70][id];
toe_x = board_half_x - toe_overlap;
toe_length = 1.55;
connector_toe_z = board_z+8.49;

pocket_lip = board_thickness;
toe_taper = 3.20;
toe_height = 2.60;
clip_slope = pocket_load ? 0.90 : 0.84;
window_slope = 0.86;
connector_shift_x = -0.38;
connector_shift_y = 7.75;
connector_mirror_z = connector_toe_z+toe_z+toe_height;
connector_anchor_z = connector_mirror_z-root_z;

module block(x0,x1,y0,y1,z0,z1) {
    translate([x0,y0,z0]) cube([x1-x0,y1-y0,z1-z0]);
}

module yz_prism(points,x0,x1) {
    translate([x0,0,0]) multmatrix([
        [0,0,1,0],[1,0,0,0],[0,1,0,0],[0,0,0,1]
    ]) linear_extrude(x1-x0) polygon(points);
}

module xz_prism(points,y0,y1) {
    translate([0,y1,0]) rotate([90,0,0])
        linear_extrude(y1-y0) polygon(points);
}

module rounded_rectangle(size,r) {
    hull() for (x=[-size[0]/2+r,size[0]/2-r], y=[-size[1]/2+r,size[1]/2-r])
        translate([x,y]) circle(r=r);
}

module outline() {
    translate([0,rear_y,0]) rotate([90,0,0])
        linear_extrude(rear_y-front_y)
            translate([0,height/2])
                rounded_rectangle([2*outer_x,height],corner_radius);
}

module window(knee,x0=inner_x-eps,x1=outer_x+eps) {
    base_z = toe_z - 0.72;
    front = pocket_load ? front_y-0.25 : knee-toe_length-1.20;
    rear = knee + (root_z-base_z)/window_slope;
    tip_y = front - (root_z-base_z)/(2*window_slope);
    yz_prism([[rear,root_z],[knee,base_z],[front,base_z],
              [tip_y,(base_z+root_z)/2],[front,root_z]],
             x0,x1);
}

module rails_and_stops(front_guides=true) {
    // Close the lower front seam while clearing all leads during the lifted
    // slide. The apron also ties both stop ribs into the side walls.
    if (front_guides)
        yz_prism([[front_y,floor_thickness-eps],[front_y+2.25,floor_thickness-eps],
                  [front_y+0.60,3.15],[front_y,3.15]], -inner_x-eps,inner_x+eps);
    for (side=[-1,1]) scale([side,1,1])
        block(board_half_x-1.10,inner_x+eps,front_y,rear_inner_y+eps,floor_thickness-eps,board_z);
    // The low ribs take terminal screw pressure. Their forward ramps meet
    // the PCB front edge once the clips have limited upward movement.
    for (x=stop_x) {
        block(x-stop_width/2,x+stop_width/2,front_y,rear_inner_y+eps,floor_thickness-eps,board_z);
        if (front_guides)
            yz_prism([[front_y,board_z-eps],[stop_y+eps,board_z-eps],
                      [stop_y-stop_rise,board_z+stop_rise],[front_y,board_z+stop_rise]],
                     x-stop_width/2,x+stop_width/2);
    }
}

module pcb_pocket_rim() {
    // PCB outline centred at KiCad (101.605, 52.15), wire side at -Y.
    // Leave the central mouth open for the terminal and its pin tails.
    // Reduce forward play so the connector shoulder stays under the hooks.
    front_fit = connector_retainer ? 0.245 : 0;
    difference() {
        for (side=[-1,1]) scale([side,1,1])
            block(11.9,inner_x+eps,front_y,rear_inner_y+eps,
                  board_z-eps,board_z+pocket_lip);
        translate([0,0,board_z-2*eps]) linear_extrude(pocket_lip+3*eps)
            offset(delta=0.25)
                polygon([[-13.495,13.50],[13.505,13.50],[13.505,-11.50+front_fit],
                         [11.544184,-13.466743+front_fit],[-11.50224,-13.497433+front_fit],
                         [-13.505,-11.48+front_fit]]);
    }
}

module corner_stop_braces() {
    // Support the inner ends of the chamfer stops down to the floor.
    // The rear face ramps up at 45 degrees in the print orientation.
    brace_end_y = -13.10;
    for (side=[-1,1]) scale([side,1,1])
        yz_prism([[front_y,floor_thickness-eps],
                  [brace_end_y+board_z-floor_thickness+eps,floor_thickness-eps],
                  [brace_end_y,board_z],[front_y,board_z]],
                 11.55,board_half_x-1.10+eps);
}

module screw_port(x) {
    a = screw_radius/sqrt(2);
    translate([x,screw_y,roof_z-eps]) linear_extrude(height-roof_z+2*eps)
        hull() for (y=screw_slot_shifts)
            translate([0,y]) union() {
                circle(r=screw_radius);
                polygon([[-a,-a],[a,-a],[0,-2*a]]);
            }
}

module sticker_recess() {
    // Bevel the pocket. Its front edge rebuilds the raised rim gradually.
    translate([0,label_y,0]) hull() {
        translate([0,0,roof_z+roof_thickness])
            linear_extrude(eps) rounded_rectangle(label_size,label_radius);
        translate([0,0,height+eps])
            linear_extrude(eps) offset(delta=label_bevel)
                rounded_rectangle(label_size,label_radius);
    }
}

module frame(left_clip_knee=left_knee,right_clip_knee=right_knee) {
    difference() {
        union() {
            difference() {
                outline();
                block(-inner_x,inner_x,front_y-eps,rear_inner_y,floor_thickness,roof_z);
                if (!connector_retainer)
                    for (side=[-1,1]) scale([side,1,1])
                        window(side == 1 ? right_clip_knee : left_clip_knee);
            }
            rails_and_stops(front_guides=!pocket_load);
            if (pocket_load) pcb_pocket_rim();
            if (connector_retainer) {
                corner_stop_braces();
                // Hold down the rear PCB edge just behind the J1 housing.
                block(-1.25,1.25,13.10,rear_inner_y+eps,
                      board_z+board_thickness+0.34,board_z+board_thickness+1.14);
                // Limit rear travel so the toe can sit closer to the step.
                block(-inner_x,inner_x,board_rear+connector_rear_play,rear_inner_y+eps,
                      board_z-eps,board_z+board_thickness);
                for (side=[-1,1]) scale([side,1,1])
                    translate([0,0,floor_thickness-eps])
                        linear_extrude(connector_anchor_z-floor_thickness+2*eps)
                            polygon([[board_half_x+0.18,front_y+connector_shift_y],
                                     [inner_x+eps,front_y+connector_shift_y],
                                     [inner_x+eps,right_knee+connector_shift_y+0.45],
                                     [board_half_x+0.18,right_knee+connector_shift_y]]);
            }
        }
        if (connector_retainer)
            for (side=[-1,1]) scale([side,1,1]) connector_slot();
        sticker_recess();
        for (x=screw_x) screw_port(x);
        for (x=[-10,-6,-2,2,6,10])
            translate([x,rear_y+eps,9.80+floor_thickness-wall]) rotate([90,0,0])
                linear_extrude(wall+2*eps) rounded_rectangle([1.30,5.50],0.65);
    }
}

module clip_toe(knee) {
    front = pocket_load ? front_y+0.10 : knee-toe_length;
    // Start just outside the board edge and leave a longer full-width land.
    ramp_start_x = pocket_load ? board_half_x+0.235 : stem_x+eps;
    ramp_end = pocket_load ? -13.15 : front;
    translate([0,0,toe_z]) linear_extrude(toe_height)
        polygon(concat([[toe_x,ramp_end]],
                       pocket_load ? [[ramp_start_x,front]] : [],
                       [[stem_x+eps,front],[stem_x+eps,knee+toe_taper],[toe_x,knee]]));
}

module clip_stem(tip_z, anchor_z, front, rear) {
    direction = sign(anchor_z-tip_z);
    xz_prism([[stem_x,tip_z],[outer_x,tip_z],
              [outer_x,anchor_z+direction*eps],[inner_x,anchor_z+direction*eps],
              [inner_x,anchor_z],[stem_x,anchor_z-direction*1.65]],
             front,rear);
}

module unflexed_clip(knee,pcb_toe=true) {
    front = pocket_load ? front_y : knee-toe_length-0.20;
    rear = knee + (root_z+eps-toe_z)/clip_slope;
    intersection() {
        yz_prism([[front,toe_z],[knee,toe_z],[rear,root_z+eps],[front,root_z+eps]],
                 toe_x-eps,outer_x+0.60);
        union() {
            clip_stem(toe_z,root_z,front,rear+eps);
            if (pcb_toe) clip_toe(knee);
            // Low pull tab for release, with a rearward print ramp.
            translate([0,0,toe_z+0.20]) linear_extrude(1.40)
                polygon([[outer_x-eps,knee-1.34],[outer_x+0.50,knee-1.34],
                         [outer_x+0.50,knee-0.57],[outer_x-eps,knee+0.04]]);
        }
    }
}

module clip(knee,travel=0) {
    k = travel/(root_z-toe_z);
    multmatrix([[1,0,-k,k*root_z],[0,1,0,0],[0,0,1,0],[0,0,0,1]])
        unflexed_clip(knee);
}

module connector_arm_placement() {
    // The connector clip uses the PCB clip arm flipped vertically.
    translate([connector_shift_x,connector_shift_y,connector_mirror_z])
        mirror([0,0,1]) children();
}

module connector_slot() {
    connector_arm_placement()
        window(right_knee,inner_x-0.60,outer_x-connector_shift_x+eps);
}

module connector_clip(travel=0) {
    k = travel/(root_z-toe_z);
    multmatrix([[1,0,k,-k*connector_anchor_z],[0,1,0,0],[0,0,1,0],[0,0,0,1]])
        union() {
            connector_arm_placement() unflexed_clip(right_knee,pcb_toe=false);
            // The square leading edge leaves a wide, flat bearing face.
            // Taper only the rear edge so the toe prints without supports.
            stem_edge = stem_x+connector_shift_x+eps;
            pad_x = 11.50;
            // DB126V shoulder spans Y=-7.00 to -6.00 on the 8 W footprint.
            pad_front = -6.84;
            pad_rear = -5.95;
            translate([0,0,connector_toe_z]) linear_extrude(2.40)
                polygon([[pad_x,pad_front],[stem_edge,pad_front],
                         [stem_edge,pad_rear+stem_edge-pad_x+0.05],[pad_x,pad_rear]]);
        }
}

module body(travel=0) {
    frame();
    for (side=[-1,1]) scale([side,1,1])
        if (connector_retainer) connector_clip(travel);
        else clip(side == 1 ? right_knee : left_knee,travel);
}

if (part == "body")
    translate([outer_x+0.50,0,rear_y]) rotate([-90,0,0]) body();
else if (part == "assembled") body(spread);
else if (part == "frame") frame();
else if (part == "right_clip" || part == "left_clip")
    scale([part == "left_clip" ? -1 : 1,1,1])
        if (connector_retainer) connector_clip(spread);
        else clip(part == "left_clip" ? left_knee : right_knee,spread);
else assert(false,str("Unknown enclosure part: ",part));

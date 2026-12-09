// SPDX-License-Identifier: CERN-OHL-P-2.0
// Adapted from IEC plastic2.scad, copyright Peter Isza, 2025.

module rear_pcb_support_profile(x, y) {
    intersection() {
        rounded_box_outline(rear_inner_size + 2 * eps, rear_inner_radius + eps);
        translate([x, y]) square(rear_support_width, center = true);
    }
}

module rear_box() {
    pcb_back_z = pcb_front_z + pcb_thickness;
    mouth_z = frame_back_z + rear_mouth_gap;
    floor_z = pcb_back_z + rear_gap;
    back_z = floor_z + rear_back_thickness;

    sleeve_depth = 3.8;
    screw_clearance_diameter = 2.8;
    head_diameter = 4.5;
    head_depth = 1.5;

    difference() {
        union() {
            difference() {
                translate([0, 0, mouth_z])
                    linear_extrude(back_z - mouth_z)
                        rounded_box_outline(box_size, box_radius);
                translate([0, 0, mouth_z - eps])
                    linear_extrude(floor_z - mouth_z + eps)
                        rounded_box_outline(rear_inner_size, rear_inner_radius);
            }

            // Extend the bosses slightly into the shell and back plate to join them.
            translate([0, 0, pcb_back_z])
                linear_extrude(floor_z - pcb_back_z + eps)
                    for (x = [-corner_pitch, corner_pitch], y = [-corner_pitch, corner_pitch])
                        rear_pcb_support_profile(x, y);
        }

        // Insulated wires approach around the outside of the north wall.
        translate([wire_opening_x, box_size / 2 + eps, wire_opening_center_z])
            rotate([90, 0, 0])
                linear_extrude(rear_wall + 2 * eps)
                    rounded_slot([wire_opening_width, wire_opening_height], 0.8);

        for (x = [-corner_pitch, corner_pitch], y = [-corner_pitch, corner_pitch]) {
            translate([x, y, pcb_back_z - eps])
                cylinder(d = rear_sleeve_pocket_diameter, h = sleeve_depth + eps, $fn = 48);
            translate([x, y, pcb_back_z - eps])
                cylinder(d = screw_clearance_diameter, h = back_z - pcb_back_z + 2 * eps, $fn = 40);
            translate([x, y, back_z - head_depth])
                cylinder(d = head_diameter, h = head_depth + eps, $fn = 48);
        }
    }
}

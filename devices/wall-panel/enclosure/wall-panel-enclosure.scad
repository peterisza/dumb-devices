// SPDX-License-Identifier: CERN-OHL-P-2.0
// Based on the IEC wall-panel plastic2.scad enclosure, copyright Peter Isza, 2025.
// Adapted for the Dumb Devices 24 V PCB, top-side U6, and dedicated sensor chamber.

/* [View] */
part = "assembly"; // [assembly,frame,rear,frame-print,rear-print]
show_front_stack = false;

/* [Hidden] */
include <dimensions.scad>
include <rear-box.scad>
use <../../../shared/wall-mount-slot.scad>

$fn = 96;

module rounded_box_outline(size, radius) {
    intersection() {
        square([size, size], center = true);
        circle(r = radius);
    }
}

module rounded_slot(size, radius) {
    offset(r = radius)
        square(size - [2 * radius, 2 * radius], center = true);
}

module frame_mount_cutouts() {
    for (angle = [0:90:270])
        rotate(angle)
            translate([0, 0, frame_front_z])
                wall_mount_slot(mount_pitch_r, mount_adjust_angle,
                                frame_back_z - frame_front_z, mount_head_d, mount_slot_d);
}

// Keep the existing solid lands around the screws when cutting the air grooves.
// Only the land spans the chord. The screw opening follows the arc on both sides.
module mount_groove_keepouts() {
    for (angle = [0:90:270])
        rotate(angle)
            hull()
                for (i = [-4:4])
                    let(a = mount_adjust_angle * i / 4)
                    translate([mount_pitch_r * sin(a), mount_pitch_r * cos(a), frame_front_z])
                        for (level = [[-eps, mount_head_d], [1.3 - eps, mount_slot_d]])
                            translate([0, 0, level.x])
                                cylinder(d = level.y + 2 * mount_groove_padding, h = eps, $fn = 40);
}

module front_screw_sleeve_profile(x, y) {
    intersection() {
        circle(r = rear_inner_radius - front_sleeve_clip_clearance);
        translate([x, y]) circle(d = front_sleeve_diameter, $fn = 48);
    }
}

module board_clamps() {
    clip_size = rear_inner_size - 0.6;
    clip_radius = rear_inner_radius - 0.25;
    origin_z = frame_back_z - eps;
    screw_sleeve_end_z = pcb_front_z + pcb_thickness + 3.5;
    for (x = [-corner_pitch, corner_pitch], y = [-corner_pitch, corner_pitch])
        difference() {
            union() {
                translate([0, 0, origin_z])
                    linear_extrude(pcb_front_z - origin_z)
                        intersection() {
                            rounded_box_outline(clip_size, clip_radius);
                            translate([x, y]) square(front_clamp_width, center = true);
                        }
                translate([0, 0, origin_z])
                    linear_extrude(screw_sleeve_end_z - origin_z)
                        front_screw_sleeve_profile(x, y);
            }
            translate([x, y, frame_back_z + 0.8])
                cylinder(d = front_screw_pilot_diameter,
                         h = screw_sleeve_end_z - frame_back_z, $fn = 40);
            translate([x, y, screw_sleeve_end_z - front_screw_pilot_lead_in])
                cylinder(d1 = front_screw_pilot_diameter,
                         d2 = front_screw_pilot_diameter + 2 * (front_screw_pilot_lead_in + eps),
                         h = front_screw_pilot_lead_in + eps, $fn = 40);
        }
}

module rear_locators() {
    // Locators follow the original clipped-box perimeter and center the rear shell.
    clearance = rear_locator_clearance;
    translate([0, 0, frame_back_z - eps])
        linear_extrude(2 + eps)
            intersection() {
                circle(r = box_radius);
                difference() {
                    rounded_box_outline(box_size + 2 * clearance + 2.4,
                                        box_radius + clearance + 2.4);
                    rounded_box_outline(box_size + 2 * clearance, box_radius + clearance);
                }
            }
}

module rear_overlap_lip() {
    clearance = 0.3;
    wall = 0.8;
    depth = 2.5;
    outside = rear_inner_size - 2 * clearance;
    radius = rear_inner_radius - clearance;
    low_z = 2.0;

    difference() {
        translate([0, 0, frame_back_z - eps])
            linear_extrude(depth + eps)
                difference() {
                    rounded_box_outline(outside, radius);
                    rounded_box_outline(outside - 2 * wall, radius - wall);
                }

        // Keep the rear overlap lip outside the socket path.
        for (x = [-socket_spacing / 2, socket_spacing / 2])
            translate([x, 0, frame_back_z - 2 * eps])
                linear_extrude(depth + 3 * eps)
                    square([socket_cutout.x + 2 * socket_guide_wall, socket_cutout.y], center = true);
        translate([terminal_x, outside / 2, low_z])
            linear_extrude(depth)
                square([terminal_relief_size.x, 3], center = true);
    }
}

module diagonal_ribs() {
    difference() {
        for (angle = [45, 135])
            rotate([0, 0, angle])
                translate([0, 0, frame_back_z - 0.6])
                    linear_extrude(2)
                        square([2 * sqrt(2) * corner_pitch, 2], center = true);

        // Keep the screw-terminal envelope clear of the raised rib.
        translate([terminal_x, terminal_screw_y, frame_back_z - 0.6 - eps])
            linear_extrude(2 + 2 * eps)
                rounded_slot(terminal_relief_size, 0.6);
    }
}

module faceplate_standoffs(cutout = false) {
    for (angle = [0:90:270])
        rotate([0, 0, angle])
            translate([31.5, 31.5, 0])
                rotate([0, 0, 45])
                    if (cutout) {
                        cube([5, 11, 10], center = true);
                    } else {
                        translate([0, -0.5, frame_back_z - 0.4])
                            cube([4, 11, 0.8], center = true);
                        translate([0, 3, frame_back_z + 0.48])
                            cube([4, 1.5, 1.0], center = true);
                    }
}

module sensor_chamber_body() {
    assert(sensor_wall_thickness > 0 && sensor_wall_thickness <= sensor_landing_width,
           "Sensor wall must fit on the PCB landing band");
    translate([sensor_landing_center.x, sensor_landing_center.y, frame_back_z - eps])
        linear_extrude(pcb_front_z - frame_back_z + eps)
            square(sensor_wall_outer, center = true);
}

module iec_groove(offset, angle = 0, start = -groove_end, end = groove_end) {
    // Taper out toward the front PCB, with straight ends at the separators.
    depth = front_groove_depth + eps;
    rotate(angle)
        translate([0, offset, frame_front_z + front_groove_depth])
            intersection() {
                mirror([0, 0, 1])
                    linear_extrude(depth, scale = iec_groove_taper)
                        square([2 * groove_end, iec_groove_width], center = true);
                translate([start, -iec_groove_width, -depth])
                    cube([end - start, 2 * iec_groove_width, depth]);
            }
}

module sensor_throat() {
    // One continuous opening forms the port and the chamber up to the PCB.
    translate([sensor_landing_center.x, sensor_landing_center.y, frame_front_z - eps])
        linear_extrude(pcb_front_z - frame_front_z + 2 * eps)
            rounded_slot(sensor_wall_inner, sensor_throat_corner_radius);
}

module sensor_air_cutouts() {
    // The lower-right corner of the IEC grid serves both sensors.
    difference() {
        union() {
            iec_groove(lower_groove_y, start = groove_separator_width / 2);
            iec_groove(-iec_groove_pitch, angle = 90,
                       end = -socket_foot_relief.y / 2 - groove_separator_width);
            // The chamber-sized port opens directly into the horizontal groove.
            sensor_throat();
        }
        // Protect the land below the right socket across the full flared groove width.
        translate([iec_groove_pitch, -socket_foot_relief.y / 2, frame_front_z - eps])
            linear_extrude(front_groove_depth + 2 * eps)
                offset(r = groove_separator_width)
                    square([iec_groove_width * iec_groove_taper, eps], center = true);
        mount_groove_keepouts();
    }
}

module terminal_bypass(half_width) {
    // The shallow widening fades into the straight groove at each end.
    runout = half_width + terminal_groove_blend;
    shoulder = [for (step = [0:8])
        let(t = step / 8)
        [runout - terminal_groove_blend * t,
         iec_groove_width / 2 + terminal_bypass_extension * t * t * (3 - 2 * t)]];
    translate([terminal_x, iec_groove_pitch, frame_front_z + front_groove_depth])
        mirror([0, 0, 1])
            linear_extrude(front_groove_depth + eps, scale = [1, iec_groove_taper], slices = 4)
                polygon(concat([[-runout, 0], [runout, 0]], shoulder,
                               [for (i = [len(shoulder) - 1 : -1 : 0])
                                   [-shoulder[i].x, shoulder[i].y]]));
}

module terminal_screw_land(half_width) {
    // Flare the apron into the uninterrupted material below the groove.
    shoulder_radius = 0.8;
    groove_near_edge = iec_groove_pitch - iec_groove_width * iec_groove_taper / 2;
    hull() {
        terminal_screw_bores(clearance = terminal_groove_padding);
        for (side = [-1, 1])
            translate([terminal_x + side * (half_width + terminal_groove_blend),
                       groove_near_edge - shoulder_radius, frame_front_z - eps])
                cylinder(r = shoulder_radius, h = frame_back_z - frame_front_z + 2 * eps, $fn = 60);
    }
}

module upper_electronics_groove(terminal_half_width) {
    groove_floor = frame_front_z + front_groove_depth;
    floor_edge_y = iec_groove_pitch + iec_groove_width / 2 + terminal_bypass_extension;
    difference() {
        union() {
            iec_groove(iec_groove_pitch);
            terminal_bypass(terminal_half_width);
        }
        terminal_screw_land(terminal_half_width);
        // Straighten the room-facing edge below the mount while retaining width at the floor.
        hull() {
            translate([-iec_groove_pitch, terminal_bypass_face_y, frame_front_z - eps])
                cube([2 * iec_groove_pitch, frame_size / 2 - terminal_bypass_face_y, eps]);
            translate([-iec_groove_pitch, floor_edge_y, groove_floor])
                cube([2 * iec_groove_pitch, frame_size / 2 - floor_edge_y, eps]);
        }
    }
}

module electronics_air_cutouts() {
    terminal_half_width = terminal_pitch + driver_hole_diameter / 2 + terminal_groove_padding;
    difference() {
        union() {
            upper_electronics_groove(terminal_half_width);
            iec_groove(iec_groove_pitch, angle = 90);
            iec_groove(-iec_groove_pitch, angle = 90, start = -socket_foot_relief.y / 2);
            // Bring the divider up to the sound groove without narrowing the sound path.
            iec_groove(lower_groove_y, end = buzzer.x + sound_groove_width / 2 + 2 * eps);
            // The fitted sockets fill their guide openings. Vent through the grooves directly.
            for (vent = electronics_vent_centers)
                translate([vent.x, vent.y, frame_front_z - eps])
                    cylinder(d = electronics_vent_diameter,
                             h = frame_back_z - frame_front_z + 2 * eps, $fn = 40);
        }
        mount_groove_keepouts();
    }
}

module socket_guides() {
    outside = socket_cutout + 2 * socket_guide_wall * [1, 1];
    for (side = [-1, 1])
        scale([side, 1, 1])
            translate([socket_spacing / 2, 0, frame_back_z - eps])
                linear_extrude(socket_guide_end_z - frame_back_z + eps)
                    intersection() {
                        rounded_slot(outside, socket_cutout_radius + socket_guide_wall);
                        // The rear shell backs the outboard side without narrowing the slot.
                        translate([-outside.x / 2, -outside.y / 2])
                            square([(outside.x + socket_cutout.x) / 2 - eps, outside.y]);
                    }
}

module socket_opening(x) {
    bevel_depth = (socket_foot_relief.x - socket_cutout.x) / 2;
    translate([x, 0, frame_front_z - eps]) {
        linear_extrude(socket_guide_end_z - frame_front_z + 2 * eps)
            rounded_slot(socket_cutout, socket_cutout_radius);
        linear_extrude(socket_foot_relief_depth + eps)
            rounded_slot(socket_foot_relief, 0.6);
        hull() {
            translate([0, 0, socket_foot_relief_depth])
                linear_extrude(eps) rounded_slot(socket_foot_relief, 0.6);
            translate([0, 0, socket_foot_relief_depth + bevel_depth])
                linear_extrude(eps) rounded_slot(socket_cutout, socket_cutout_radius);
        }
    }
    // Let the male header carriers find the guides as the main board is seated.
    translate([x, 0, socket_guide_end_z - socket_guide_lead_in - eps])
        hull() {
            linear_extrude(eps) rounded_slot(socket_cutout, socket_cutout_radius);
            translate([0, 0, socket_guide_lead_in + eps])
                linear_extrude(eps)
                    rounded_slot(socket_cutout + 2 * socket_guide_lead_in * [1, 1],
                                 socket_cutout_radius + socket_guide_lead_in);
        }
}

module sound_cutout() {
    groove_floor = frame_front_z + front_groove_depth;
    translate([0, 0, frame_front_z - eps])
        linear_extrude(front_groove_depth + eps)
            hull()
                for (y = [buzzer.y, lower_groove_y])
                    translate([buzzer.x, y]) circle(d = sound_groove_width, $fn = 48);
    translate([buzzer.x, buzzer.y, groove_floor - eps])
        cylinder(d = sound_hole_diameter, h = frame_back_z - groove_floor + 2 * eps, $fn = 60);
}

module terminal_screw_bores(clearance = 0) {
    for (x = [terminal_x - terminal_pitch, terminal_x, terminal_x + terminal_pitch])
        translate([x, terminal_screw_y, frame_front_z - eps])
            cylinder(d = driver_hole_diameter + 2 * clearance,
                     h = frame_back_z - frame_front_z + 2 * eps, $fn = 60);
}

module terminal_relief() {
    translate([terminal_x, terminal_screw_y, frame_back_z - terminal_relief_depth])
        linear_extrude(terminal_relief_depth + eps)
            rounded_slot(terminal_relief_size, 0.6);
}

module label_recess() {
    floor_size = label_size + [0.50, 0.50];
    bevel = 0.32;
    radius = 0.90;
    translate([label_center.x, label_center.y, frame_front_z])
        hull() {
            translate([0, 0, -eps])
                linear_extrude(eps) rounded_slot(floor_size + [2*bevel, 2*bevel], radius + bevel);
            translate([0, 0, label_recess_depth - eps])
                linear_extrude(eps) rounded_slot(floor_size, radius);
        }
}

module front_frame() {
    assert(front_groove_depth > 0 && frame_back_z - frame_front_z - front_groove_depth >= 1.2,
           "Vent grooves must leave at least 1.2 mm of backing");
    difference() {
        union() {
            translate([0, 0, frame_front_z])
                linear_extrude(frame_back_z - frame_front_z)
                    square([frame_size, frame_size], center = true);
            diagonal_ribs();
            board_clamps();
            rear_locators();
            rear_overlap_lip();
            sensor_chamber_body();
            socket_guides();
        }
        for (x = [-socket_spacing / 2, socket_spacing / 2]) socket_opening(x);
        terminal_screw_bores();
        sensor_air_cutouts();
        electronics_air_cutouts();
        sound_cutout();
        terminal_relief();
        label_recess();
        frame_mount_cutouts();
        faceplate_standoffs(cutout = true);
    }
    faceplate_standoffs();
}

module front_stack_preview() {
    translate([0, 0, frame_front_z - front_pcb_thickness / 2])
        color([0.08, 0.30, 0.20, 0.42])
            cube([frame_size, frame_size, front_pcb_thickness], center = true);
    translate([0, 0, frame_front_z - front_pcb_thickness - faceplate_thickness / 2])
        color([0.83, 0.91, 0.95, 0.32])
            cube([frame_size, frame_size, faceplate_thickness], center = true);
}

module enclosure_part() {
    if (part == "assembly") {
        color("Gainsboro") front_frame();
        color("SlateGray") rear_box();
        if (show_front_stack) %front_stack_preview();
    } else if (part == "frame") {
        front_frame();
    } else if (part == "rear") {
        rear_box();
    } else if (part == "frame-print") {
        translate([0, 0, -frame_front_z]) front_frame();
    } else if (part == "rear-print") {
        translate([0, 0, pcb_front_z + pcb_thickness + rear_gap + rear_back_thickness])
            rotate([0, 180, 0]) rear_box();
    } else {
        assert(false, str("Unknown enclosure part: ", part));
    }
}

// From the room, the viewing direction is +Z, so physical +X is to the left.
mirror([1, 0, 0]) enclosure_part();

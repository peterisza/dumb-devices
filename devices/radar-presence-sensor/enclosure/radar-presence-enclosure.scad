// SPDX-License-Identifier: CERN-OHL-P-2.0
// Dumb Devices radar presence sensor — hidden bayonet carrier and finished face

/* [View] */
part = "assembly"; // [assembly, bayonet-entry, latch-release, pcb-latch, exploded, section, wall-base, front-cover, wall-base-print, front-cover-print, faceplate-2d, faceplate-3d]
show_pcb = true;
show_faceplate = true;

/* [Hidden] */
include <dimensions.scad>
use <../../../shared/wall-mount-slot.scad>
$fn = 96;

// === 2D Profile Helpers ===
module cover_outer_2d() {
    if (faceplate_shape == "square") {
        s = cover_outer_d - 2 * cover_square_r;
        offset(r = cover_square_r) square([s, s], center = true);
    } else {
        circle(d = cover_outer_d);
    }
}

module pcb_outline_2d(clearance = 0) {
    intersection() {
        circle(r = pcb_radius + clearance);
        translate([0, (pcb_north_y + pcb_south_y) / 2])
            square([2 * (pcb_half_x + clearance),
                    (pcb_north_y - pcb_south_y) + 2 * clearance], center = true);
    }
}

module rear_bucket_2d(r_outer, half_x, north_y, south_y) {
    // Circular envelope clipped to the four flats of the PCB bucket.
    intersection() {
        circle(r = r_outer);
        translate([0, (north_y + south_y) / 2])
            square([2 * half_x, north_y - south_y], center = true);
    }
}

module rounded_rect_2d(size, r) {
    offset(r = r) square([size.x - 2 * r, size.y - 2 * r], center = true);
}

module sector_2d(inner_r, outer_r, from, to) {
    steps = ceil((to - from) / 2);
    angles = [for (i = [0:steps]) from + (to - from) * i / steps];
    polygon(concat(
        [for (a = angles) [outer_r * cos(a), outer_r * sin(a)]],
        [for (i = [steps:-1:0]) [inner_r * cos(angles[i]), inner_r * sin(angles[i])]]
    ));
}

// Cubic Bézier coordinate with unit endpoints.
function blend_coordinate(t, c1, c2) =
    3 * (1 - t) * (1 - t) * t * c1 + 3 * (1 - t) * t * t * c2 + t * t * t;

// The interior side of the lug eases into both the plate and the flat head.
function bayonet_blend_profile(t) =
    let(ease = t*t*t * (10 + t * (-15 + 6*t)),
        head_z = bayonet_head_z + bayonet_head_thickness)
    [bayonet_root_inner + (bayonet_neck_inner - 0.30 - bayonet_root_inner) * t,
     window_web_back_z + (head_z - window_web_back_z) * ease];

module index_mark(angle) {
    // Open the alignment mark to the rim so it has no thin outer lip.
    depth = 2.15;
    rotate([0, 0, angle])
        translate([flange_outer_d / 2 - depth, -1.3, flange_front_z - eps])
            cube([depth + eps, 2.6, 0.65 + eps]);
}

// The leading edge of each lug follows this track towards a = 0.
// A flat at the stop removes the ramp's tendency to turn the cover back.
function track_height(a) =
    let(t = min(1, max(0, (a - bayonet_flat) / (bayonet_ramp_start - bayonet_flat))))
    bayonet_head_z + bayonet_take_up - (bayonet_running_gap + bayonet_take_up) * t;

module track_cut(lock_edge, end, neck, outer, back) {
    // Cut the open back above a continuous ramp. Triangles follow the arc
    // so neither the sloping floor nor the round sides need planar quads.
    angles = concat([-1, 0, bayonet_flat],
                    [for (i = [1:16]) bayonet_flat + (bayonet_ramp_start - bayonet_flat)*i/16],
                    [for (a = [bayonet_ramp_start + 1:1:floor(end)]) a], [end + 1]);
    points = [for (a = angles)
        for (p = [[neck, track_height(a)], [outer, track_height(a)], [outer, back], [neck, back]])
            [p.x*cos(lock_edge + a), p.x*sin(lock_edge + a), p.y]];
    last = 4 * (len(angles) - 1);
    faces = [for (i = [0:4:last - 4], j = [0:3])
        let(u = i + j, v = i + (j + 1) % 4)
            each [[u, v, v + 4], [u, v + 4, u + 4]]];
    polyhedron(points, concat([[0, 3, 2, 1]], faces,
                             [[last, last + 1, last + 2, last + 3]]), convexity = 6);
}

// Build up just the two locking corners. The slot cut below shapes the
// working face and the ramp from the same stock. End inside the sweep,
// where the ramp has already dropped below the continuous seat.
module bayonet_stop(angle, width) {
    south = sin(angle) < 0;
    wall = south ? -rear_south_outer_y : rear_north_outer_y;
    cable_edge = wire_slot_size.x / 2 - terminal_pos.x;
    lock = angle - width / 2 - (south ? 180 : 0);
    back = bayonet_receiver_back_z;
    head_back = bayonet_head_z + bayonet_head_thickness;
    radial_flare = bayonet_backing_outer - rear_outer_radius;
    assert(track_height(bayonet_ramp_start) <= seat_back_z);
    assert(wall + min(stop_flare, back - head_back) > bayonet_head_outer * sin(lock));

    rotate([0, 0, south ? 180 : 0])
        intersection() {
            // Leave the cable exit open and give both stops the same width.
            translate([0, 0, seat_back_z - eps])
                linear_extrude(back - seat_back_z + 2 * eps)
                    intersection() {
                        translate([-rear_outer_half_x, 0])
                            square([rear_outer_half_x - cable_edge, bayonet_backing_outer]);
                        sector_2d(0.1, bayonet_backing_outer + 1, 90,
                                  lock + bayonet_ramp_start);
                    }
            // Grow out from the bucket at 45 degrees on both the flat and
            // the curved wall, then carry the full section down to the seat.
            hull()
                for (z = [back, back - radial_flare, back - stop_flare, seat_back_z])
                    translate([0, 0, z - eps])
                        linear_extrude(eps)
                            rear_bucket_2d(rear_outer_radius + min(radial_flare, back - z),
                                           rear_outer_half_x, wall + min(stop_flare, back - z), 0);
        }
}

module bayonet_slot(angle, width) {
    lock_edge = angle - width / 2;
    entry_start = lock_edge + bayonet_turn - bayonet_angle_clearance;
    entry_end = angle + width / 2 + bayonet_turn + bayonet_angle_clearance;
    entry_radius = bayonet_head_outer + bayonet_entry_clearance;
    neck = bayonet_neck_outer + bayonet_radial_clearance;
    outer = bayonet_backing_outer + 0.15;
    front = flange_front_z - eps;
    back = bayonet_receiver_back_z + eps;
    assert(bayonet_flat > 0 && bayonet_flat < bayonet_ramp_start &&
           bayonet_ramp_start < entry_start - lock_edge);
    // Trim the cuts together to give the lug one full-height end stop.
    intersection() {
        translate([0, 0, front - eps])
            linear_extrude(back - front + 2 * eps)
                sector_2d(1, max(outer, entry_radius) + 1, lock_edge, entry_end);
        union() {
            // Open the sweep all the way to the PCB cavity. Following the
            // curved hook root here leaves a thin fin beside the cable slot.
            translate([0, 0, front])
                linear_extrude(back - front)
                    sector_2d(1, neck, lock_edge - 1, entry_end + 1);
            track_cut(lock_edge, entry_end - lock_edge, neck - 0.12, outer, back);
            // Straight through the flange and backing, with no ledge to catch
            // the hook. Only the entry is oversized. The running track stays snug.
            translate([0, 0, front])
                linear_extrude(back - front)
                    sector_2d(bayonet_neck_inner, entry_radius, entry_start, entry_end + 1);
        }
    }
}

module pcb_south_toes() {
    back_y = pcb_south_y - 1.90;
    tip_y = pcb_south_y + 1.15;
    wall_y = pcb_south_y - 0.50;
    shoulder_z = pcb_front_z - 1.20;
    for (x = pcb_toe_x) {
        // Keep the entire bearing face square to the PCB.
        translate([x, back_y, shoulder_z])
            cube([pcb_toe_width, tip_y - back_y, pcb_front_z - 0.12 - shoulder_z]);

        // Blend up into the wall and round the exposed sides of the toe.
        for (a = [0:5:95])
            hull()
                for (step = [a, a + 5])
                    let(t = step / 100, run = blend_coordinate(t, 0.12, 1),
                        y = tip_y - eps - (tip_y - eps - wall_y) * run,
                        z = shoulder_z - 3.20 * blend_coordinate(t, 0, 0.88),
                        spread = 0.75 * run * run,
                        radius = 0.02 + 0.60 * run, $fn = 24)
                        translate([x + pcb_toe_width / 2, (back_y + y) / 2, z - eps / 2])
                            linear_extrude(eps)
                                rounded_rect_2d([pcb_toe_width + 2 * spread, y - back_y], radius);
    }
}

// Idealized cantilever deflection for checking the release path.
function pcb_latch_deflection(x, travel) =
    let(s = max(0, (pcb_latch_root_x - x) / (pcb_latch_root_x - pcb_latch_press_x)))
    travel * (s <= 1 ? s * s * (3 - s) / 2 : 1 + 1.5 * (s - 1));

function pcb_latch_root_blend(x) =
    pow(max(0, min(1, (x - pcb_latch_root_x + 4.0) / 4.0)), 2);

function pcb_latch_beam_inner_y(x) = pcb_latch_inner_y + 0.50 * pcb_latch_root_blend(x);

function pcb_latch_root_y(x) =
    min(pcb_latch_outer_y + 1.35 * pcb_latch_root_blend(x),
        sqrt(pow(bayonet_receiver_outer - 0.05, 2) - x * x));

module pcb_latch_nose_slice(x, travel) {
    y = pcb_latch_deflection(x, travel);
    nose_back_z = pcb_latch_back_z - 2 * eps;
    multmatrix([[0, 0, 1, x], [1, 0, 0, y], [0, 1, 0, 0], [0, 0, 0, 1]])
        linear_extrude(eps)
            polygon([
                [pcb_latch_inner_y - 0.16, pcb_latch_front_z + 0.42],
                [pcb_latch_inner_y + 0.55, pcb_latch_front_z + 0.42],
                [pcb_latch_inner_y + 0.55, nose_back_z],
                [pcb_latch_nose_y, nose_back_z],
                [pcb_latch_nose_y, nose_back_z - 0.85],
            ]);
}

module pcb_latch(travel = 0) {
    // X is the beam axis and Y is the release direction. Both are in the XY print plane.
    x = concat([for (p = [pcb_latch_tip_x:0.45:pcb_latch_root_x]) p],
               [pcb_latch_root_x, pcb_latch_anchor_x]);
    translate([0, 0, pcb_latch_front_z])
        linear_extrude(pcb_latch_back_z - pcb_latch_front_z)
            polygon(concat(
                [for (p = x)
                    [p, pcb_latch_beam_inner_y(p) + pcb_latch_deflection(p, travel)]],
                [for (i = [len(x) - 1:-1:0])
                    [x[i], pcb_latch_root_y(x[i]) + pcb_latch_deflection(x[i], travel)]]
            ));

    hull() {
        pcb_latch_nose_slice(pcb_latch_nose_x.x, travel);
        pcb_latch_nose_slice(pcb_latch_nose_x.y - eps, travel);
    }
}

module pcb_latch_anchor_2d() {
    inner = pcb_latch_beam_inner_y(pcb_latch_root_x);
    polygon([[pcb_latch_root_x, inner], [pcb_latch_anchor_x, inner],
             [pcb_latch_anchor_x, pcb_latch_root_y(pcb_latch_anchor_x)],
             [pcb_latch_root_x, pcb_latch_root_y(pcb_latch_root_x)]]);
}

module pcb_latch_anchor() {
    inner = pcb_latch_beam_inner_y(pcb_latch_root_x);
    // Tie the fixed end to the seat across the full width of the root.
    // Everything on the moving side of the root keeps its release clearance.
    translate([0, 0, seat_back_z - eps])
        linear_extrude(pcb_latch_front_z - seat_back_z + 2 * eps)
            pcb_latch_anchor_2d();

    // Taper the other end of the joint into the bucket.
    hull() {
        translate([0, 0, pcb_latch_back_z - eps])
            linear_extrude(eps)
                offset(delta = -eps)
                    pcb_latch_anchor_2d();
        translate([0, 0, pcb_back_z + 2.25 - eps])
            linear_extrude(eps)
                intersection() {
                    rear_bucket_2d(rear_outer_radius, rear_outer_half_x,
                                   rear_north_outer_y, rear_south_outer_y);
                    translate([pcb_latch_root_x + eps, inner])
                        square([pcb_latch_anchor_x - pcb_latch_root_x - 2 * eps, rear_north_outer_y - inner]);
                }
    }
}

module pcb_latch_clearance() {
    start_x = pcb_latch_tip_x - pcb_latch_gap;
    start_y = pcb_latch_inner_y - eps;

    // The carrier seat covers the full arm. Leave the gap above the
    // beam open to the outside of the bucket for support removal.
    assert(pcb_latch_front_z - seat_back_z >= 1.2);
    translate([start_x, start_y, seat_back_z])
        cube([pcb_latch_root_x - start_x, bayonet_backing_outer - start_y + eps,
              pcb_back_z - seat_back_z]);
}

module box_boss_relief() {
    // Only recess the back of the seat over the swept screw boss.
    // The flange remains continuous across the mounting plane.
    translate([0, 0, flange_back_z])
        linear_extrude(seat_back_z - flange_back_z + eps)
            offset(r = boss_relief_r)
                sector_2d(mount_pitch_r, flange_outer_d / 2,
                          -mount_adjust_angle, mount_adjust_angle);
}

// Recess only the four registration marks so the back prints flat on the bed.
module rear_label_marks() {
    assert(label_mark_depth < rear_back_wall);
    for (sx = [-1, 1], sy = [-1, 1])
        translate([0, rear_label_y, rear_back_z - label_mark_depth])
            scale([sx, sy, 1])
                translate([rear_label_size.x / 2 + label_mark_gap + label_mark_width,
                           rear_label_size.y / 2 + label_mark_gap + label_mark_width, 0])
                    for (size = [[label_mark_length, label_mark_width],
                                 [label_mark_width, label_mark_length]])
                        translate([-size.x, -size.y, 0])
                            cube([size.x, size.y, label_mark_depth + eps]);
}

module wall_base(latch_travel = 0) {
    difference() {
        union() {
            translate([0, 0, flange_front_z])
                cylinder(d = flange_outer_d, h = flange_back_z - flange_front_z);
            translate([0, 0, flange_back_z - eps])
                linear_extrude(rear_back_z - flange_back_z + eps)
                    rear_bucket_2d(rear_outer_radius, rear_outer_half_x,
                                   rear_north_outer_y, rear_south_outer_y);
            // A continuous seat joins the straight bucket walls to the rim.
            translate([0, 0, -eps])
                linear_extrude(seat_back_z + eps)
                    rear_bucket_2d(bayonet_backing_outer, rear_outer_half_x,
                                   rear_outer_half_x, -rear_outer_half_x);
            for (key = bayonet_keys)
                bayonet_stop(key.x, key.y);
        }

        rear_label_marks();

        translate([0, 0, flange_front_z - eps])
            cylinder(r = flange_opening_r, h = window_web_back_z - flange_front_z + eps);
        for (a = [90, 270]) rotate(a) box_boss_relief();
        translate([0, 0, flange_front_z - eps])
            linear_extrude(pcb_back_z - flange_front_z + eps)
                pcb_outline_2d(pcb_radial_clearance);
        translate([0, 0, pcb_back_z - eps])
            linear_extrude(rear_floor_inner_z - pcb_back_z + eps)
                pcb_outline_2d(pcb_radial_clearance - rear_shelf_width);

        for (key = bayonet_keys)
            bayonet_slot(key.x, key.y);
        pcb_latch_clearance();
        for (a = [0, 180])
            index_mark(a + bayonet_grip_angle + bayonet_turn);

        translate([terminal_pos.x, rear_north_outer_y - rear_wall - eps, wire_slot_center_z])
            rotate([-90, 0, 0])
                linear_extrude(bayonet_backing_outer - rear_north_outer_y + rear_wall + 1)
                    rounded_rect_2d(wire_slot_size, 1.2);

        for (a = [0:90:270])
            rotate([0, 0, a])
                translate([0, 0, flange_front_z])
                    wall_mount_slot(mount_pitch_r, mount_adjust_angle,
                                    flange_back_z - flange_front_z, mount_head_d, mount_slot_d);
    }
    pcb_south_toes();
    pcb_latch_anchor();
    pcb_latch(latch_travel);
}

module bayonet_key(angle, width) {
    start = angle - width / 2;
    end = angle + width / 2;
    root_z = window_web_front_z;
    difference() {
        translate([0, 0, root_z])
            linear_extrude(bayonet_head_z + bayonet_head_thickness - root_z)
                sector_2d(bayonet_neck_inner, bayonet_head_outer, start, end);
        translate([0, 0, root_z - eps])
            linear_extrude(bayonet_head_z - root_z + eps)
                sector_2d(bayonet_neck_outer, bayonet_head_outer + eps, start - 1, end + 1);
    }

    // Round the blend inside the lug's side planes.
    for (a = [0:5:95])
        hull()
            for (step = [a, a + 5])
                let(t = step / 100, profile = bayonet_blend_profile(t),
                    radius = 0.12 + 0.50 * (1 - t), $fn = 24)
                    translate([0, 0, profile.y - eps])
                        linear_extrude(eps)
                            offset(r = radius) offset(delta = -radius)
                                sector_2d(profile.x, bayonet_neck_inner + 0.60,
                                          start, end);
}

module light_chimney() {
    translate([lux_pos.x, lux_pos.y, 0])
        rotate_extrude()
            polygon([[0, window_web_back_z - eps], [chimney_root_d/2, window_web_back_z - eps],
                     [chimney_tip_d/2, chimney_taper_z], [chimney_tip_d/2, chimney_tip_z],
                     [0, chimney_tip_z]]);
}

module light_bore() {
    // Extend the tapered cut past the print face without changing its diameter there.
    slope = (chimney_mouth_d - chimney_throat_d)/2/(chimney_taper_z - window_web_front_z);
    translate([lux_pos.x, lux_pos.y, 0])
        rotate_extrude()
            polygon([[0, window_web_front_z - eps],
                     [chimney_mouth_d/2 + eps*slope, window_web_front_z - eps],
                     [chimney_throat_d/2, chimney_taper_z], [chimney_id/2, chimney_tip_z],
                     [chimney_id/2, chimney_tip_z + eps], [0, chimney_tip_z + eps]]);
}

module faceplate_tape() {
    for (s = [-1, 1])
        translate([0, s*tape_offset, faceplate_back_z + faceplate_tape_space/2])
            cube([tape_size.x, tape_size.y, faceplate_tape_space], center = true);
}

module front_cover() {
    difference() {
        union() {
            translate([0, 0, window_web_front_z])
                cylinder(r = carrier_r, h = carrier_web);
            for (key = bayonet_keys)
                bayonet_key(key.x, key.y);
            light_chimney();
        }

        light_bore();

        // Opposed edge notches give a fingernail or plastic pick a grip before
        // the acrylic is bonded. Keep them clear of the lugs and antenna.
        for (angle = [bayonet_grip_angle, bayonet_grip_angle + 180])
            rotate([0, 0, angle])
                translate([carrier_r, 0, window_web_front_z - eps])
                    linear_extrude(carrier_web + 2 * eps)
                        rounded_rect_2d([6.60, 8.50], 1.25);
    }
}

module faceplate_3d() {
    translate([0, 0, faceplate_front_z])
        linear_extrude(faceplate_thickness)
            cover_outer_2d();
}

// === Reference PCB + Key Components Mockup ===
module pcb_mockup() {
    color([0.10, 0.36, 0.20])
        translate([0, 0, pcb_front_z])
            linear_extrude(pcb_thickness)
                pcb_outline_2d(0);
    // U2 BH1730FVC-TR
    color([0.2, 0.2, 0.2])
        translate([lux_pos.x, lux_pos.y, pcb_front_z - 0.375])
            cube([1.6, 3.0, 0.75], center = true);
    // U1 HLK-LD2410S (on 2.5 mm header + 1.2 mm module PCB, rotated 180°)
    color([0.08, 0.45, 0.60])
        translate([radar_pos.x, radar_pos.y, pcb_front_z - 3.7])
            linear_extrude(1.2)
                rounded_rect_2d(radar_size, 2.0);
    // U6 DB125-3.5-3P-GN-S
    color([0.15, 0.55, 0.25])
        translate([terminal_pos.x, terminal_pos.y + terminal_body_y_offset, pcb_front_z - terminal_height / 2])
            cube([terminal_size.x, terminal_size.y, terminal_height], center = true);
    // D9 TVS
    color([0.18, 0.18, 0.20])
        translate([-7.875, 4.55, pcb_front_z - 1.25])
            cube([8.0, 6.0, 2.5], center = true);
    // U3 PY32F003
    color([0.18, 0.18, 0.20])
        translate([-6.28, -8.625, pcb_front_z - 0.55])
            cube([4.4, 6.5, 1.1], center = true);
    // J1 SWD header
    color([0.15, 0.15, 0.15])
        translate([-3.25, -14.05, pcb_front_z - 8.54 / 2])
            cube([12.7, 2.5, 8.54], center = true);
}

module assembled_parts(cover_angle = 0) {
    color([0.85, 0.86, 0.88])
        wall_base();
    if (show_pcb) pcb_mockup();
    rotate([0, 0, cover_angle]) {
        color([0.92, 0.93, 0.95]) front_cover();
        if (show_faceplate) {
            color([0.68, 0.74, 0.78]) faceplate_tape();
            color([0.94, 0.94, 0.92]) faceplate_3d();
        }
    }
}

// Room coordinates have X right, Y up and Z into the wall. Convert their
// handedness to OpenSCAD's so printed parts fit the populated PCB from the front.
mirror([1, 0, 0]) {
    if (part == "assembly") {
        assembled_parts();
    } else if (part == "bayonet-entry") {
        assembled_parts(bayonet_turn);
    } else if (part == "latch-release") {
        wall_base(pcb_latch_release);
        if (show_pcb) pcb_mockup();
    } else if (part == "pcb-latch") {
        pcb_latch();
    } else if (part == "exploded") {
        translate([0, 0, 28])
            color([0.85, 0.86, 0.88]) wall_base();
        if (show_pcb) translate([0, 0, 9]) pcb_mockup();
        translate([0, 0, -18]) color([0.92, 0.93, 0.95]) front_cover();
        if (show_faceplate) {
            translate([0, 0, -28]) color([0.68, 0.74, 0.78]) faceplate_tape();
            translate([0, 0, -38]) color([0.94, 0.94, 0.92]) faceplate_3d();
        }
    } else if (part == "section") {
        difference() {
            assembled_parts();
            translate([-60, -60, -20]) cube([120, 60, 50]);
        }
    } else if (part == "wall-base") {
        wall_base();
    } else if (part == "front-cover") {
        front_cover();
    } else if (part == "wall-base-print") {
        translate([0, 0, rear_back_z]) rotate([180, 0, 0]) wall_base();
    } else if (part == "front-cover-print") {
        translate([0, 0, -window_web_front_z]) front_cover();
    } else if (part == "faceplate-2d") {
        cover_outer_2d();
    } else if (part == "faceplate-3d") {
        faceplate_3d();
    }
}

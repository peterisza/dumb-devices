// SPDX-License-Identifier: CERN-OHL-P-2.0
// Sweep the screw profile along its pitch circle. A hull across the whole
// arc would fill the inner curve and widen the middle of the slot.
// The mounting face is at Z = 0, with the wall toward positive Z.
module wall_mount_slot(pitch_r, half_angle, thickness, head_d, width = 3.4) {
    overcut = 0.02;
    shaft = width / 2;
    mouth = head_d / 2 + overcut;
    depth = (head_d - width) / 2; // 90-degree countersink
    back = thickness + overcut;
    assert(depth > 0 && depth < thickness);

    rotate(-half_angle)
        rotate_extrude(angle = 2 * half_angle, $fn = 360)
            translate([pitch_r, 0])
                polygon([[-mouth, -overcut], [mouth, -overcut],
                         [shaft, depth], [shaft, back], [-shaft, back], [-shaft, depth]]);
    for (angle = [-half_angle, half_angle])
        rotate(angle)
            translate([pitch_r, 0, 0])
                rotate_extrude($fn = 64)
                    polygon([[0, -overcut], [mouth, -overcut],
                             [shaft, depth], [shaft, back], [0, back]]);
}

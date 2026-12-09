// Dimensions in mm. KiCad board centre (127.975, 70.700), wires at -Y.
output = "print"; // print | seated
clip_spread = 0;
board_side = 30.05;
clip_play = 0.32;
outer_half_width = board_side/2 + 0.55 + 1.70;
rear_face = board_side/2 + clip_play + 1.70;

module adapted_relay_shell() {
    device = "contact-relay";
    include <../../../shared/junction-box-enclosures/enclosure.scad>
    part = "assembled";
    spread = clip_spread;

    board_half_x = board_side/2;
    board_front = -board_side/2;
    board_rear = board_side/2;
    terminal_face = -15.00;
    screw_x = [-11.825, -8.325, -4.825, -1.325, 2.175, 5.675, 9.175, 12.675];
    screw_y = -11.30;

    // The PCB reserves Y=-3.475 to +0.525 mm for each side toe.
    left_knee = -1.55;
    right_knee = -1.55;
    toe_taper = 2.20;

    // Centre the left rib between both the U4 leads and the inboard J1 pins.
    stop_x = [-6.49, 7.425];
    stop_width = 1.50;
    stop_rise = 0.70;
}

module rear_keeper() {
    // PCB rear-left rule area in case coordinates: X=-15.025..-11.025,
    // Y=13.525..15.025. The elevated toe lets the board slide underneath.
    underside = 4.25 + 1.60 + 0.98;
    hull() {
        translate([-14.50, 14.30, underside]) cube([2.70, 0.12, 0.94]);
        translate([-14.50, rear_face - 0.92, underside]) cube([2.70, 0.30, 1.90]);
    }
}

module shell() {
    difference() {
        union() {
            adapted_relay_shell();
            rear_keeper();
        }
        // Clear the inboard J1 solder tails below the seated board. Ramp the
        // relief back to full rib height in the rear-face-down print direction.
        hull() {
            translate([-7.26, 8.00, 2.40]) cube([1.54, 3.20, 2.00]);
            translate([-7.26, 6.10, 4.30]) cube([1.54, 5.10, 0.10]);
        }
        // Low rear opening directly behind the optional humidity sensor U1.
        translate([12.30, rear_face + 0.03, 8.95])
            rotate([90, 0, 0])
                linear_extrude(1.76)
                    hull() for (z=[-1.70, 1.70]) translate([0,z]) circle(r=0.60, $fn=32);
    }
}

if (output == "seated") shell();
else if (output == "print")
    translate([outer_half_width + 0.50, 0, rear_face])
        rotate([-90, 0, 0]) shell();
else assert(false, str("Unknown output orientation: ", output));

// SPDX-License-Identifier: CERN-OHL-P-2.0
// Radar enclosure dimensions in mm. Room coordinates are mirrored in X on export.
// +X right, +Y up, +Z into the wall from the mounting surface.

faceplate_shape = "round"; // [round, square]

// KiCad board uses a 52 mm circle with four clipped edges.
pcb_radius = 26.0;
pcb_half_x = 24.5;
pcb_north_y = 17.25;
pcb_south_y = -17.75;
pcb_thickness = 1.6;
pcb_radial_clearance = 0.4;

// On a standard box the flange back sits on the finished wall. The same
// parts can sit on a recessed mounting plane to bring the face flush.
flange_front_z = -1.95;
flange_back_z = 0;
flange_outer_d = 70.0;
flange_opening_r = 26.45;
cover_outer_d = 80.0;
cover_square_r = 3.0;
carrier_proud = 0.20;
faceplate_tape_space = 0.50;
faceplate_thickness = 2.0;
faceplate_back_z = flange_front_z - carrier_proud - faceplate_tape_space;
faceplate_front_z = faceplate_back_z - faceplate_thickness;
carrier_r = 26.0;
carrier_web = 1.6;
window_web_front_z = faceplate_back_z + faceplate_tape_space;
window_web_back_z = window_web_front_z + carrier_web;

// The board stays fixed relative to the mounting plane as the cover moves.
pcb_front_z = 8.80;
pcb_back_z = pcb_front_z + pcb_thickness;
rear_wall = 1.6;
rear_outer_radius = pcb_radius + pcb_radial_clearance + rear_wall;
rear_outer_half_x = pcb_half_x + pcb_radial_clearance + rear_wall;
rear_north_outer_y = pcb_north_y + pcb_radial_clearance + rear_wall;
rear_south_outer_y = pcb_south_y - pcb_radial_clearance - rear_wall;
rear_shelf_width = 1.6;
rear_pin_clearance = 2.6;
rear_back_wall = 1.6;
rear_floor_inner_z = pcb_back_z + rear_pin_clearance;
rear_back_z = rear_floor_inner_z + rear_back_wall;

// Exterior label, with the bus strip toward the north cable entry.
rear_label_size = [36, 20];
rear_label_y = 5.5;
label_mark_gap = 0.35;
label_mark_width = 0.8;
label_mark_length = 3.5;
label_mark_depth = 0.20;

lux_pos = [0, 0];
// The wall tapers early enough to pass the near edge of the radar module.
chimney_mouth_d = 10.0;
artwork_window_d = 12.0;
chimney_id = 4.0;
chimney_throat_d = 4.60;
chimney_tip_d = 7.0;
chimney_root_d = 13.0;
chimney_taper_z = pcb_front_z - 4.0;
chimney_tip_z = pcb_front_z - 1.15;
tape_size = [28, 8];
tape_offset = 16.5;

radar_pos = [13.9, 0.0];
radar_size = [20.0, 20.0];
terminal_pos = [-7.925, 12.025];
terminal_size = [11.2, 8.4];
terminal_body_y_offset = 0.2;
terminal_height = 8.8;
wire_slot_size = [12.0, 5.4];
wire_slot_center_z = pcb_front_z - 3.8;

// Two fixed south toes and an in-plane north latch.
pcb_toe_x = [-16.90, 5.85]; // Keep the full right toe inside the diagonal stop.
pcb_toe_width = 7.0;
pcb_latch_tip_x = 0.40;
pcb_latch_root_x = 19.45;
pcb_latch_anchor_x = 20.85;
// Grow the beam towards the carrier, keeping the jaw at the PCB edge.
pcb_latch_inner_y = pcb_north_y + pcb_radial_clearance;
pcb_latch_width = 1.60;
pcb_latch_height = 6.20;
pcb_latch_outer_y = pcb_latch_inner_y + pcb_latch_width;
pcb_latch_back_z = pcb_front_z - 0.20;
pcb_latch_front_z = pcb_latch_back_z - pcb_latch_height;
pcb_latch_gap = 0.60;
pcb_latch_nose_x = [0.70, 5.30];
pcb_latch_nose_y = pcb_north_y - 1.50;
pcb_latch_press_x = 2.45;
pcb_latch_release = 2.75;         // Sideways travel at the press point

// The complete sweep lies between adjacent screw bosses. Either hook
// fits either opening. Keep the upper stop to the left of the cable slot.
bayonet_lock_angle = 138;
bayonet_width = 13;
bayonet_keys = [for (a = [0, 180]) [bayonet_lock_angle + a, bayonet_width]];
bayonet_turn = 15;
bayonet_angle_clearance = 1.75; // Per side, about 0.86 mm at the hook tip
bayonet_entry_clearance = 0.75; // Radial clearance beyond the hook at insertion
bayonet_neck_inner = 24.35;
bayonet_neck_outer = 26.55;
bayonet_head_outer = 28.15;
bayonet_receiver_outer = 28.50;
bayonet_backing_outer = 28.80;
bayonet_receiver_back_z = 6.60;
bayonet_radial_clearance = 0.36;
bayonet_head_z = window_web_front_z + 3.49;
bayonet_head_thickness = 2.8;
bayonet_grip_angle = 35;
bayonet_root_inner = 21.50; // Clear the outer corner of the terminal while turning.
stop_flare = 3.0;          // Local extension beyond the straight bucket wall.

// Bridge the bucket flats to the rim at the carrier seating plane.
seat_back_z = window_web_back_z + rear_wall;
boss_relief_r = 6.20; // Allow Ø12 mm top and bottom bosses throughout levelling.
bayonet_running_gap = 0.35;
bayonet_take_up = 0.08; // Nominal squeeze at the stop. Reduce to loosen.
bayonet_ramp_start = 11; // Degrees remaining to the clockwise stop
bayonet_flat = 4;
bayonet_track_z = bayonet_head_z - bayonet_running_gap;

mount_pitch_r = 30.0;
mount_slot_d = 3.4;
mount_head_d = 6.0;               // 90-degree flat-head M3, up to Ø5.6 mm
mount_adjust_angle = 6;

eps = 0.02;

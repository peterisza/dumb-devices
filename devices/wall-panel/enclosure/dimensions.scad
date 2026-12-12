// SPDX-License-Identifier: CERN-OHL-P-2.0
// Millimetres. The enclosure retains the IEC plastic2.scad frame and box basis.

// Layout coordinates are read from the room side. Z increases toward the wall.
// wall-panel-enclosure.scad flips X when mapping these to the physical model.
pcb_origin = [108.2, 87.24];
function pcb_xy(x, y) = [x - pcb_origin[0], pcb_origin[1] - y];

frame_size = 80;
frame_front_z = -1.2;
frame_back_z = 1.2;
pcb_front_z = 10.7;
pcb_thickness = 1.6;
rear_gap = 5;
rear_wall = 1.6;
rear_back_thickness = 1.2;
rear_mouth_gap = 0.1;
rear_locator_clearance = 0.4;
rear_inner_size = 42.8;
rear_inner_radius = 27.2;
box_size = rear_inner_size + 2 * rear_wall;
box_radius = rear_inner_radius + rear_wall;
corner_pitch = 17.7;
front_clamp_width = 6.8;
front_sleeve_diameter = 4.8;
front_sleeve_clip_clearance = 0.15; // Clearance to the circular inner wall of the rear shell.
front_screw_pilot_diameter = 1.85;
front_screw_pilot_lead_in = 0.10; // Small 45-degree entry chamfer.
rear_support_width = 8.9;
rear_sleeve_pocket_diameter = 5.2;

socket_spacing = 38.6;
// Hanxia C48641757 housing, with clearance for the two sockets to seat together.
socket_housing_clearance = 0.25;
socket_cutout = [2.5, 25.9] + 2 * socket_housing_clearance * [1, 1];
socket_cutout_radius = 0.15;
socket_foot_relief = [6.4, 28];
socket_foot_relief_depth = 0.65;
socket_guide_wall = 1.5;
socket_guide_board_clearance = 1.7;
socket_guide_lead_in = 0.4;
socket_guide_end_z = pcb_front_z - socket_guide_board_clearance;

// U6, DB125-3.5-3P-GN-S, rotated 180 degrees to face the north wall.
terminal = pcb_xy(100.7, 70.95);
terminal_x = terminal.x;
terminal_screw_y = pcb_xy(100.7, 70.65).y;
terminal_pitch = 3.5;
driver_hole_diameter = 3.0;
label_size = [13.5, 9];
label_screw_gap = 1.59;
label_recess_depth = 0.24;
label_center = [terminal_x, terminal_screw_y - driver_hole_diameter / 2
                                    - label_screw_gap - label_size.y / 2];
terminal_groove_padding = 1.8;
terminal_bypass_extension = 1.1;
terminal_bypass_face_y = 22.95;
terminal_groove_blend = 1.8;
terminal_relief_size = [12.8, 8.9];
terminal_relief_depth = 0.35;

// The north cable entry is aligned with the three outward-facing terminals.
wire_opening_x = terminal_x;
wire_opening_width = 11.0;
wire_opening_center_z = pcb_front_z - 3.25;
wire_opening_height = 5.0;

// The wall is centered in the 2.5 mm named rule area on the main PCB.
sensor_landing_center = pcb_xy(115.80, 101.75);
sensor_landing_outer = [12.5, 13.1];
sensor_landing_width = 2.5;
sensor_wall_thickness = 1.5;
sensor_wall_outer = sensor_landing_outer - (sensor_landing_width - sensor_wall_thickness) * [1, 1];
sensor_wall_inner = sensor_wall_outer - 2 * sensor_wall_thickness * [1, 1];
sensor_throat_corner_radius = 0.6;

// The front PCB closes the four IEC grooves on the room side.
front_groove_depth = 1.1;
iec_groove_pitch = 19.2;
iec_groove_width = 7;
iec_groove_taper = 1.15;
groove_end = frame_size / 2 + 3;
groove_separator_width = 2.5;
mount_pitch_r = 30;
mount_adjust_angle = 9.5;
mount_slot_d = 3.4;
mount_head_d = 6.2;
mount_groove_padding = 3.5;
lower_groove_y = -iec_groove_pitch - 0.5; // Leave room below the right socket.

// Dedicated ports between the outer air grooves and the electronics cavity.
electronics_vent_diameter = 2.2;
electronics_vent_centers = [[4, 18.8], [7, 18.8], [10, 18.8],
                            [-13, -18.8], [-10, -18.8], [-7, -18.8]];

buzzer = pcb_xy(101.65, 101.50);
sound_hole_diameter = 3.5;
sound_groove_width = 4.4;

front_pcb_thickness = 0.8;
faceplate_thickness = 2;
eps = 0.02;

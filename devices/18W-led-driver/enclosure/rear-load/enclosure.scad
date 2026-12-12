// KiCad PCB centre (99.95, 97.40). Wire entry at negative Y.
board_half_x = 15.50;
board_front = -15.50;
board_rear = 15.50;
terminal_front = -15.60;
terminal_x = [-12.50,-7.50,-2.50,2.50,7.50,12.50];
screw_y = -11.70;
screw_r = 2.00;
wire_height = 3.90;
wire_d = 3.60;
below_pcb = 2.30;
button_half = 3.75;
button_face_inset = 0.30;
arm_tip_relief = [0,0.85];
tallest_height = 11.80;
component_headroom = 9.50 + 2.00; // Measured C2 height plus clearance, above the PCB top.
terminal_roof = [0.25,-7.80]; // Gap above the terminal and rear edge of its top.
terminal_support_x = [-10.00,10.00];
// The strip behind J1 is clear on both PCB layouts.
// The rail keeps 0.12 mm of overlap after full latch and board travel.
rear_pads = [[0.68,-0.20,11.80]];
sticker_size = [30.50,24.00];
sensor_vent_x = [];

include <../../../../shared/junction-box-enclosures/rear-load.scad>

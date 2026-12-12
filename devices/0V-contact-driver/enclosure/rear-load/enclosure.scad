// KiCad PCB centre (58.50, 60.05). Wire entry at negative Y.
board_half_x = 14.752;
board_front = -13.85;
board_rear = 13.85;
terminal_front = -13.90;
// U4 pin 4 (NC) is covered at the wire-entry face and at the roof.
terminal_x = [-12.00,-8.50,-5.00,2.00,5.50,9.00,12.50];
// Set back from the pad row to match the first print fit.
screw_y = -9.55;
screw_r = 1.50;
wire_height = 3.70;
wire_d = 2.80;
below_pcb = 2.25;
button_half = 3.00;
button_face_inset = -0.25;
arm_tip_relief = [0,0];
tallest_height = 10.20;
terminal_support_x = [-10.25,7.25];
rear_pads = [[0.52,-8.15,-5.65],[0.52,5.00,9.30]];
sticker_size = [29.50,21.50];
sensor_vent_x = [];

include <../../../../shared/junction-box-enclosures/rear-load.scad>

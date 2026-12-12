# Passive touch front

[Lab measurement guide](../../../lab-test-points.md)

Use the two existing sockets. All 16 signals are capacitive electrodes. There is no supply or ground on this board. The bonded, room-facing side stays free of copper and probe openings.

With the front detached and unpowered, use a mating header to check continuity. Pin 1 faces the top. On each socket, pins 1 and 3 share one electrode and pins 8 and 10 share another. Check for shorts between all other electrode nets.

| Socket | Mates to base | Electrode numbers in pin order, 1 through 10 |
| --- | --- | --- |
| U1 | U5 | 1, 0, 1, 2, 3, 4, 5, 6, 7, 6 |
| U2 | U4 | 9, 8, 9, 10, 11, 12, 13, 14, 15, 14 |

Remove the fixture and fit the 0.8 mm PCB against the 2.0 mm faceplate without an air gap. With the base connected, log all 16 CY8CMBR3116 channels at idle and while touching each region. Check baseline noise, touch response, sliding transitions and adjacent-column coupling without leads attached to electrodes.

| Column from the room | Controller channels from top to bottom |
| --- | --- |
| Outer left | 8, 6, 4, 1 |
| Inner left | 7, 5, 0, 2 |
| Inner right | 9, 11, 13, 15 |
| Outer right | 10, 12, 14, 3 |

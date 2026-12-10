# Dumb Devices development project

In this project, we are building a smart home system where the philosophy is the opposite of IoT. The only smart device (and the only one connected to the internet) is the central Raspberry Pi.

The goal is to make the peripherals as dumb and cheap as possible. Zero-config. There shouldn't be any changeable settings or addresses stored in non-volatile memory. We are developing sensors, wall panels, actuators, PWM led drivers and other nodes. When a device is connected to the bus, it should appear in the app running on the Raspberry Pi without any configuration.

The first series of these devices should be manufacturable on JLCPCB, and cost-optimized for low-volume production. Some geek enthusiasts should be able to order their Dumb Devices from JLCPCB. Where the enclosure is not standard, JLCPCB can 3D-print that too.

## Fault tolerance

The Dumb Devices should be protected against various kinds of user error: miswiring, reverse polarity, shorts or disconnection of wires, but also electrical errors such as overvoltage, overcurrent or undervoltage.

The protection should not rely solely on the firmware. If there is an external error and a firmware fails to respond, a fuse might blow but there shouldn't be any catastrophic failure such as a thermal runaway.

## Parts choice

We should optimize the initial version of Dumb Devices for low-volume JLCPCB manufacturing (PCB + PCBA). Therefore, "basic" or "promotional extended" parts are preferred. As for the "extended" parts, the number of different part types should be minimized. If possible, all Dumb Devices will use a PY32 microcontroller, preferably a PY32F002B. Unfortunately this microcontroller doesn't have a high-speed external oscillator, only a low-speed 32.768 kHz one. Some nodes are outdoor nodes and time precision is needed for the communication over a wide temperature range. Therefore, all devices will have a 32.768 kHz crystal and a small piece of firmware that will constantly adjust the internal oscillator through the HSI trimming register. This can be achieved by periodically measuring the elapsed LSE ticks and the clock ticks. This adjustment logic should be in a well-defined separate file.

It would be great to fit in the "Economic PCBA" category to lower the cost. Therefore, the initial version of the panels will be single sided.

In many devices, 5V VDD is needed because we will be controlling FETs. The PY32F002B microcontroller is very power-efficient, so we are using an LDO for the 5V. Where an indicator led is needed, we will use a green and a red LED in parallel in the opposite direction, with a large enough resistor to limit the current to about 1-2mA. Only one color can be turned on at a time. This is to limit the power consumption on the 5V line and avoid the need to use a more complicated switching DC-DC converter.

## Programming language

We can use the simple features of `C++` for clearer syntax, but nothing that has a significant memory / cpu footprint. No heap, no dynamic memory allocation, etc. etc. So it should basically be a C code written in `C++` style.

## Bus interface

Three-wire 24V bus: 0V, data, 24V. The data line is also 24V at 10000 baud 8N1 (idle = 24V). There is a single central small bus controller device that connects to a Raspberry Pi via USB and has a 20mA transistor-based current limiter on the data line. The goal is for one line to serve 30-60 dumb devices over a 100m+ line. The bus topology is arbitrary.

The nodes have a voltage divider on the data line fed directly into a GPIO pin functioning as UART RX. For transmitting, there is an N-channel MOSFET with a series gate resistor to limit the slew rate and reduce EMI. 

Any node may initiate communication when the bus looks idle. The standard collision detection will be as follows: A device tries to send a byte. If it receives the same byte, it will continue with the next byte. If it doesn't, that's a collision and  it will wait a random amount of idle bus time (between 1 ms and 16 ms) before retrying. 

Special bus line errors:
  1. Short to 24V: The line stays idle despite sending (the pull-down FET must survive this short burst of high current). If this happens even for one bit, the device should go into data-24V short fault mode until a power cycle or reset. In this mode, the device can receive but not send anything on the bus.
  2. Short to 0V: If the line stays low for more than 10ms, the device should go into data-0V short mode. In this mode, and exit this fault mode when the bus goes idle again.

The data line short modes should not override or delete existing other faults.

The RX line can use the built-in serial port peripheral (not inverted). However, on the PY32F002B, the TX line has to use bit-banging, because it is inverted but this mcu doesn't support inverted USART output. A 10kHz timer interrupt is probably suitable for this purpose. This has a downside of more CPU usage, but it allows for an additional, more precise, bit-level collision detection. It doesn't have to be mid-bit. Just before we set the output for the upcoming bit, we can check the input. This is additional to the byte-level collision detection. After a detected collision, the device should stop sending immediately.

The devices will have a 32-bit unique ID. I think PY32F002B does have a 128-bit UUID, but I am not sure whether any 32-bit part of that can be used for this purpose. Maybe we can XOR the four 32-bit words to get the 32-bit UUID.

Regarding the discovery: no separate discovery function is needed because all devices send their status periodically. However, the controller may issue a broadcast get status (0x00) message.

There is no dedicated response message type. Every message can be interpreted as a stand-alone message. For example the status message is the same when it is triggered by the get status command or when sent on a state change. That said, the timing should be adjusted. When responding to a targeted command, the device can send the response right away, but for broadcast commands, it should pick a random delay between 1 and 100ms. When there is a collision, it should revert to the standard random bus idle time.

## Communications Library

The communications layer should be implemented as a header-only portable `C++` library. It should only use a small subset of `C++` for more straightforward syntax, but no dynamic memory allocation, no heap, no templates, no STL, no smart pointers, no other advanced features. It should not contain any hardware specific code. The interface should be as simple as possible with simple function calls.

## Frame format

The communication will use frames. Frame length maximum: 64 bytes. After each frame, the bus has to be idle for at least 1ms: EOF. When the EOF signal comes, the incoming frame should be processed (check length-64 == recv_length, check CRC, process content). If the current frame length exceeds 64 bytes, we should stop writing the buffer to avoid overflow. And then, when the EOF happens, reject the frame. Byte order: little-endian.

### Lighting-specific frame format

This is a legacy frame format for compatibility with my older garden lights. The library only has to be able send this kind of frame but not receive it, and we should turn off this feature with a macro for this device to save space. 

| Section | Size | Description |
| -------- | -------- | -------- |
| Number of lights | 1 | maximum 29 |
| RGBW values | number of lights * 2 | Each light is 4x4 RGBW |
| Fade time | 2 | Resolution: 1ms |
| Brightness | 1 |  |
| CRC-8 | 1 |  |

### General frame format

| Section | Size | Description |
| -------- | -------- | -------- |
| Message length + 64 | 1 | the +64 is needed to differentiate from the legacy frame formats |
| Node address | 4 | 32-bit node ID, or 0xFFFFFFFF for broadcast |
| Message/command type | 1 | LSB = 0: controller->device command, LSB = 1: device->controller message, 0x80..0xFF: device-specific |
| Message data | 0..50 |  |
| CRC-16 | 2 | CRC-16/CCITT-FALSE (0x1021, init 0xFFFF, refin/refout false, xorout 0) |

### Command type 0x00 --- get status

no message data

### Command type 0x02 --- reset

no message data

### Command type 0x04 --- debug messages

message data format:
| Section | Size | Description |
| -------- | -------- | -------- |
| Debug message switch | 1 | 0: off, >0: on |

### Message type 0x01 --- status

message data format:
| Section | Size | Description |
| -------- | -------- | -------- |
| Device type | 2 |  |
| Error bits | 1 | |
| Power consumption | 2 | in 0.01A, 0xFFFF: n/a |
| Internal temperature | 1 | signed int8_t, resolution: 1C, 0x80: n/a |
| Device-specific status data | 0..43 | |

error bits:
| Bit | Description |
| -------- | -------- |
| 0 | Error |
| 1 | Overcurrent |
| 2 | Undercurrent |
| 3 | Undervoltage |
| 4 | Overtemperature |
| 5..7 | Reserved |

### Message type 0x03 --- debug
| Section | Size | Description |
| -------- | -------- | -------- |
| Debug message | 0..50 | Custom device-specific message, can be any type, even text |

# 24V AC irrigation valve driver

Device type: 0x0001

This device is designed to drive standard 24V AC irrigation valves from the 24V DC bus (Hunter, Rain Bird, etc.). The trick is to apply the 24V DC and switch the polarity at a 120 Hz frequency, so the valve will see a 60 Hz square signal instead of a sine. A simple driver interrupt can be used for this purpose. The driver is AT8236 which is a clone of DRV8870.

An active valve will automatically turn off 5 minutes after the last set command. In order to keep it open for a longer time, the set command needs to be issued periodically.

The CURRENT_SENSE line should be read with the ADC, and smoothed with a moving window average. If the average current is more than 500mA or less than 100mA (with a reasonable amount of settlement time), the device should turn off the valve, go into fault state (overcurrent or undercurrent) until a reset command or a power cycle.

The VBUS_SENSE line should be also read with the ADC. Whenever the voltage is less than 19V and the controller is trying to activate a valve, or the voltage drops below 19V when a valve is active, the device should go into fault state (undervoltage) until a reset command or a power cycle.

The OUTPUT_SENSE line should be treated as a GPIO input. It is HIGH when at least one of the solenoid driver outputs is at 24V. However, when the solenoid driver IC's current limit kicks in, it will go LOW during the active period. So, after the 60 Hz polarity switch, we should wait a few microseconds (maybe look at the datasheet to determine how much), and if the OUTPUT_SENSE goes LOW until the next period, the device should turn off all valves and go into overcurrent fault mode until a reset command or a power cycle. This can probably be achieved with a GPIO interrupt.

The device will send a status message 10 seconds after startup, on every state change, and also every 5 minutes.

The device is still accessible during the fault state, but it won't turn on the valves. On an activate valve command, it will just resend the status which contains the error.

## Indicator LED behavior

Idle: continuous green led
Valve active: green led blinking
Fault: red led blinking

## Valve driver bus Interface

### Command type 0x80 --- set output

| Section | Size | Description |
| -------- | -------- | -------- |
| activate valve | 1 | 0: all off, >0: 1-based valve index |

### Status data

| Section | Size | Description |
| -------- | -------- | -------- |
| number of valves | 1 |  |
| valve status | 1 | 0: all off, >0: 1-based valve index |


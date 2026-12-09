// Minimal PY32F002B program that uses the whole device stack, for measuring
// flash and RAM (make check). Linked without any library: a runtime library
// call (division, memcpy, memset...) in the bus code fails the link.
//
// Not a working firmware: the "registers" are plain variables.
#include "ddbus/device.h"

using namespace ddbus;

// What a device firmware would own for the bus.
RxFrame        g_rx[2];
TxSlot         g_tx[1];
Port           g_port;
Device         g_dev;
uint8_t        g_status[4];
const Identity g_id = {{1, 2, 3, 4, 5, 6, 7, 8}, {9, 9, 9, 9, 9, 9, 9, 9}, 1, 1, 1, "Size test", 9};

// Stand-ins for GPIO and UART registers.
volatile uint32_t g_pin_in, g_pin_out, g_uart_sr, g_uart_dr, g_ms, g_sink;

extern "C" void TIM14_IRQHandler() {
    bool line = g_pin_in & 1;
    int  rx   = (g_uart_sr & 0x20) ? (int)(g_uart_dr & 0xFF) : -1;
    bool fe   = (g_uart_sr & 0x02) != 0;
    g_pin_out = g_port.tick(line, rx, fe);
    if (!g_port.needs_ticks()) g_sink = 1; // the port would stop the timer here
}

int main() {
    uint8_t id[8];
    device_id_from_uid((const uint8_t*)0x1FFF0000u, 16, id);
    g_sink = id[0];
    PortConfig c = {&kDefaultTiming, seed_from_id(g_id.device_id), g_rx, 2, g_tx, 1};
    g_port.init(c);
    g_dev.init(&g_port, &g_id, g_status, 4, g_ms);
    for (;;) {
        link::Message m;
        DeviceEvent   e = g_dev.poll(g_ms, m);
        if (e == kDevCommand) {
            g_status[3] = m.data[0];
            g_dev.state_changed();
        }
        if (e == kDevDebug) g_dev.send(link::kDebug, g_status, 4);
        g_sink = e;
    }
}

extern "C" void Reset_Handler() {
    main();
}

extern "C" void Default_Handler() {
    for (;;) {}
}

// Vector table: initial SP, reset, 14 core exceptions, then 32 interrupts (TIM14 = IRQ 19).
typedef void (*Vector)();
__attribute__((section(".isr_vector"), used)) const Vector g_vectors[16 + 32] = {
    (Vector)0x20000C00, Reset_Handler,   Default_Handler, Default_Handler, Default_Handler,
    Default_Handler,    Default_Handler, Default_Handler, Default_Handler, Default_Handler,
    Default_Handler,    Default_Handler, Default_Handler, Default_Handler, Default_Handler,
    Default_Handler,
    Default_Handler, Default_Handler, Default_Handler, Default_Handler, Default_Handler,
    Default_Handler, Default_Handler, Default_Handler, Default_Handler, Default_Handler,
    Default_Handler, Default_Handler, Default_Handler, Default_Handler, Default_Handler,
    Default_Handler, Default_Handler, Default_Handler, Default_Handler, TIM14_IRQHandler,
};

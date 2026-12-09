// Controller unit checks. The full behaviour (scans, assignment, sending,
// retries) is exercised end to end by the simulator scenarios.
#include "check.h"
#include "ddbus/controller.h"

using namespace ddbus;
using namespace ddbus::link;

namespace {

RxFrame        g_rx[4];
TxSlot         g_tx[4];
Port           g_port;
ControllerLine g_line;

void inject(const uint8_t* f, uint8_t n) {
    RxFrame& r = g_rx[g_port.mac.rx_w];
    copy(r.data, f, n);
    r.len           = n;
    g_port.mac.rx_w = (uint8_t)((g_port.mac.rx_w + 1) % 4);
}

// Lets the "MAC" finish every committed frame and returns how many there were.
int drain(uint8_t* last_type = 0, uint8_t* last_addr = 0) {
    int n = 0;
    for (int i = 0; i < 4; i++)
        if (g_tx[i].state == kTxReady) {
            if (last_type) *last_type = g_tx[i].data[2];
            if (last_addr) *last_addr = g_tx[i].data[1];
            g_tx[i].state = kTxDone;
            n++;
        }
    return n;
}

} // namespace

void test_controller() {
    PortConfig c = {&kDefaultTiming, 1, g_rx, 4, g_tx, 4};
    g_port.init(c);
    g_line.init(&g_port, 0);
    CtrlEvent e;
    uint8_t   f[kMaxFrame];

    // Starts with an identify scan.
    g_line.poll(0, e);
    uint8_t type = 0, addr = 0;
    CHECK_EQ(drain(&type, &addr), 1);
    CHECK_EQ(type, kIdentify | kTypeR);
    CHECK_EQ(addr, kAddrBroadcast);

    // An assigned device answers from address 3: it appears.
    uint8_t adv[23] = {kProtocolVersion, 1, 2, 3, 4, 5, 6, 7, 8};
    uint8_t n       = build(f, kAddrBackward | 3, kAdvertisement, adv, sizeof adv);
    inject(f, n);
    bool appeared = false;
    for (int k = 0; k < 4 && g_line.poll(1, e); k++) appeared |= e.type == kCtrlDeviceAppeared && e.addr == 3;
    CHECK(appeared);
    CHECK_EQ(g_line.find(adv + 1), 3);

    // Unknown device ID.
    uint8_t other[8] = {9, 9, 9, 9, 9, 9, 9, 9};
    CHECK_EQ(g_line.submit(other, 0x81 | kTypeR, 0, 0, 1), kSubmitUnknown);
    CHECK_EQ(g_line.submit(adv + 1, 0x81 | kTypeR, 0, 0, 1), kSubmitOk);

    // Unsolicited status from address 3: the controller acks it with the status number.
    uint8_t st[5] = {42, 0, 0x10, 0, 25};
    n             = build(f, kAddrBackward | 3, kStatus | kTypeR, st, sizeof st);
    inject(f, n);
    bool message = false;
    while (g_line.poll(2, e)) message |= e.type == kCtrlDeviceMessage && e.data[0] == 42;
    CHECK(message);
    bool acked = false;
    for (int i = 0; i < 4; i++)
        if (g_tx[i].state == kTxReady && g_tx[i].data[2] == kAck && g_tx[i].data[1] == 3 && g_tx[i].data[3] == 42)
            acked = true;
    CHECK(acked);
}

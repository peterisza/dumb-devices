#include "check.h"
#include "ddbus/device.h"

using namespace ddbus;
using namespace ddbus::link;

namespace {

struct DevRig {
    RxFrame  rx[2];
    TxSlot   tx[1];
    Port     port;
    Device   dev;
    Identity id;
    uint8_t  status[4];
    uint32_t now;

    void init(uint8_t id_byte) {
        for (int i = 0; i < 8; i++) {
            id.device_id[i] = (uint8_t)(id_byte + i);
            id.vendor_id[i] = (uint8_t)(0xA0 + i);
        }
        id.product_id = 0x1234;
        id.hw_version = 2;
        id.fw_version = 0x0105;
        id.name       = "Test lamp";
        id.name_len   = 9;
        status[0] = 0; status[1] = 0x10; status[2] = 0; status[3] = 25;
        PortConfig c = {&kDefaultTiming, seed_from_id(id.device_id), rx, 2, tx, 1};
        port.init(c);
        now = 1000;
        dev.init(&port, &id, status, 4, now);
    }
    // Puts a frame into the RX ring the way the MAC would.
    void inject(const uint8_t* f, uint8_t n) {
        RxFrame& r = rx[port.mac.rx_w];
        copy(r.data, f, n);
        r.len   = n;
        r.flags = 0;
        port.mac.rx_w = (uint8_t)((port.mac.rx_w + 1) % 2);
    }
    DeviceEvent poll(Message& m) { return dev.poll(now, m); }
    // The MAC finished our frame.
    void finish(uint8_t state = kTxDone) { tx[0].state = state; }
};

uint8_t frame(uint8_t* f, uint8_t addr, uint8_t type, const uint8_t* d = 0, uint8_t n = 0) {
    return build(f, addr, type, d, n);
}

} // namespace

void test_device() {
    // FNV-1a 64 reference values: "" -> cbf29ce484222325, "a" -> af63dc4c8601ec8c
    uint8_t h[8];
    device_id_from_uid((const uint8_t*)"", 0, h);
    CHECK_EQ(get_u32(h), 0x84222325u);
    CHECK_EQ(get_u32(h + 4), 0xCBF29CE4u);
    device_id_from_uid((const uint8_t*)"a", 1, h);
    CHECK_EQ(get_u32(h), 0x8601EC8Cu);
    CHECK_EQ(get_u32(h + 4), 0xAF63DC4Cu);

    DevRig  r;
    Message m;
    uint8_t f[kMaxFrame];
    r.init(0x10);

    // Unassigned: first advertisement after 0.5-3 s, from 0xFE, unsolicited.
    CHECK_EQ(r.poll(m), kDevNone);
    CHECK_EQ(r.tx[0].state, kTxFree);
    r.now += 3000;
    r.poll(m);
    CHECK_EQ(r.tx[0].state, kTxReady);
    CHECK_EQ(r.tx[0].access, kAccessUnsolicited);
    CHECK_EQ(r.tx[0].data[1], kAddrUnassigned);
    CHECK_EQ(r.tx[0].data[2], kAdvertisement);
    CHECK_EQ(check(r.tx[0].data, r.tx[0].len), kOk);
    CHECK_EQ(r.tx[0].data[3], kProtocolVersion);
    CHECK_EQ(r.tx[0].data[4], 0x10); // device ID
    CHECK_EQ(r.tx[0].len, 3 + 23 + 9 + 2);
    r.finish();
    r.poll(m);
    CHECK_EQ(r.tx[0].state, kTxFree); // next one only after the backoff

    // Assign: our ID gets address 7 (another device gets 2).
    uint8_t a[4 + 16];
    put_u32(a, (1u << 2) | (1u << 7));
    for (int i = 0; i < 8; i++) a[4 + i] = (uint8_t)(0x50 + i);      // address 2: someone else
    for (int i = 0; i < 8; i++) a[12 + i] = r.id.device_id[i];       // address 7: us
    uint8_t n = frame(f, kAddrBroadcast, kAssign | kTypeR, a, 20);
    r.inject(f, n);
    CHECK_EQ(r.poll(m), kDevNone);
    CHECK_EQ(r.dev.addr, 7);
    CHECK_EQ(r.tx[0].state, kTxReady); // advertisement from the new address, reply access
    CHECK_EQ(r.tx[0].access, kAccessReply);
    CHECK_EQ(r.tx[0].data[1], kAddrBackward | 7);
    CHECK_EQ(r.tx[0].data[2], kAdvertisement);
    r.finish();
    r.poll(m);

    // Get status with R: status reply without R, carrying status number and app bytes.
    n = frame(f, 7, kGetStatus | kTypeR);
    r.inject(f, n);
    r.poll(m);
    CHECK_EQ(r.tx[0].state, kTxReady);
    CHECK_EQ(r.tx[0].access, kAccessReply);
    CHECK_EQ(r.tx[0].data[2], kStatus);
    CHECK_EQ(r.tx[0].data[3], 0); // status number
    CHECK_EQ(r.tx[0].data[7], 25); // temperature
    r.finish();
    r.poll(m);

    // Product command with R: returned to the app, reply built on the next poll with the new state.
    uint8_t level = 70;
    n = frame(f, 7, 0x81 | kTypeR, &level, 1);
    r.inject(f, n);
    CHECK_EQ(r.poll(m), kDevCommand);
    CHECK_EQ(m.type, 0x81);
    CHECK_EQ(m.data[0], 70);
    CHECK_EQ(r.tx[0].state, kTxFree);
    r.status[3] = 26;
    r.dev.state_changed(); // caused by an R command: no unsolicited status
    r.poll(m);
    CHECK_EQ(r.tx[0].state, kTxReady);
    CHECK_EQ(r.tx[0].access, kAccessReply);
    CHECK_EQ(r.tx[0].data[3], 1);
    CHECK_EQ(r.tx[0].data[7], 26);
    r.finish();
    r.poll(m);
    CHECK_EQ(r.dev.unsol, 0);

    // Unsolicited status: sent with R, acked by matching number.
    r.dev.state_changed();
    r.poll(m);
    CHECK_EQ(r.tx[0].state, kTxReady);
    CHECK_EQ(r.tx[0].access, kAccessUnsolicited);
    CHECK_EQ(r.tx[0].data[2], kStatus | kTypeR);
    uint8_t num = r.tx[0].data[3];
    CHECK_EQ(num, 2);
    r.finish();
    r.port.phy.idle = 10;
    r.poll(m);
    CHECK_EQ(r.dev.wait_ack, 1);
    uint8_t wrong = (uint8_t)(num - 1);
    n = frame(f, 7, kAck, &wrong, 1);
    r.inject(f, n);
    r.poll(m);
    CHECK_EQ(r.dev.unsol, 1); // wrong number: still pending
    n = frame(f, 7, kAck, &num, 1);
    r.inject(f, n);
    r.poll(m);
    CHECK_EQ(r.dev.unsol, 0);
    CHECK_EQ(r.dev.wait_ack, 0);

    // The state changes while the status is on the bus: the new one goes out
    // without waiting for an ack to the old one.
    r.dev.state_changed();
    r.poll(m);
    CHECK_EQ(r.tx[0].state, kTxReady);
    r.tx[0].state = kTxSending; // on the bus
    r.dev.state_changed();
    r.finish();
    r.port.phy.idle = 10;
    r.poll(m);
    CHECK_EQ(r.dev.wait_ack, 0);
    CHECK_EQ(r.tx[0].state, kTxReady);
    CHECK_EQ(r.tx[0].data[3], r.dev.status_num);
    r.finish();
    r.poll(m);
    n = frame(f, 7, kAck, &r.dev.status_num, 1);
    r.inject(f, n);
    r.poll(m);
    CHECK_EQ(r.dev.unsol, 0);

        // No ack: 3 attempts, then the status is dropped.
    r.dev.state_changed();
    for (int attempt = 0; attempt < 3; attempt++) {
        r.port.phy.idle = 10;
        r.poll(m);
        CHECK_EQ(r.tx[0].state, kTxReady);
        r.finish();
        r.poll(m);
        r.port.phy.gaps++; // 30 ms of idle bus without an ack
        r.poll(m);
    }
    CHECK_EQ(r.dev.unsol, 0);
    CHECK_EQ(r.tx[0].state, kTxFree);
    r.port.phy.idle = 10; // our next frames restart the idle count

    // A reply withdraws a waiting unsolicited status and goes first.
    r.dev.state_changed();
    r.poll(m);
    CHECK_EQ(r.tx[0].access, kAccessUnsolicited);
    n = frame(f, 7, kGetStatus | kTypeR);
    r.inject(f, n);
    r.poll(m);
    CHECK_EQ(r.tx[0].cancel, 1);
    r.port.mac.tick(PhyEvent{0, 0}, 1, false); // the ISR handles the cancel
    r.poll(m);
    CHECK_EQ(r.tx[0].access, kAccessReply);
    r.finish();
    r.poll(m);
    CHECK_EQ(r.tx[0].access, kAccessUnsolicited); // the status follows
    r.finish();
    r.poll(m);
    n = frame(f, 7, kAck, &r.dev.status_num, 1);
    r.inject(f, n);
    r.poll(m);

    // Unknown standard type with R still gets a status.
    n = frame(f, 7, 0x3A | kTypeR);
    r.inject(f, n);
    r.poll(m);
    CHECK_EQ(r.tx[0].state, kTxReady);
    CHECK_EQ(r.tx[0].data[2], kStatus);
    r.finish();
    r.poll(m);

    // Packed frame: our entry.
    uint8_t entries[2] = {11, 22};
    n = build_packed(f, (1u << 3) | (1u << 7), 0x82, entries, 1);
    r.inject(f, n);
    CHECK_EQ(r.poll(m), kDevCommand);
    CHECK_EQ(m.data[0], 22);
    r.poll(m);

    // Lost address: someone else is assigned address 7 -> outputs off, unassigned.
    put_u32(a, 1u << 7);
    for (int i = 0; i < 8; i++) a[4 + i] = (uint8_t)(0x60 + i);
    n = frame(f, kAddrBroadcast, kAssign | kTypeR, a, 12);
    r.inject(f, n);
    CHECK_EQ(r.poll(m), kDevAllOff);
    CHECK_EQ(r.dev.addr, -1);

    // Identify while unassigned: advertisement from 0xFE as a reply.
    n = frame(f, kAddrBroadcast, kIdentify | kTypeR);
    r.inject(f, n);
    r.poll(m);
    CHECK_EQ(r.tx[0].state, kTxReady);
    CHECK_EQ(r.tx[0].access, kAccessReply);
    CHECK_EQ(r.tx[0].data[1], kAddrUnassigned);
    r.finish();
    r.poll(m);

    // Line warning: a short reported by the MAC, sticky for 60 s.
    r.port.mac.short_count++;
    CHECK_EQ(r.poll(m), kDevLineWarning);
    CHECK_EQ(r.dev.warning, 0x06);
    r.now += 59000;
    CHECK_EQ(r.poll(m), kDevNone);
    CHECK_EQ(r.dev.warning, 0x06);
    r.now += 2000;
    CHECK_EQ(r.poll(m), kDevLineWarning);
    CHECK_EQ(r.dev.warning, 0);

    // Reset.
    r.init(0x10);
    n = frame(f, kAddrBroadcast, kReset);
    r.inject(f, n);
    CHECK_EQ(r.poll(m), kDevReset);

    // Enter update mode: only for our vendor ID, product ID and hardware
    // version. With R (unicast), the status reply goes out first.
    r.init(0x10);
    put_u32(a, 1u << 3);
    for (int i = 0; i < 8; i++) a[4 + i] = r.id.device_id[i];
    n = frame(f, kAddrBroadcast, kAssign | kTypeR, a, 12);
    r.inject(f, n);
    r.poll(m);
    CHECK_EQ(r.dev.addr, 3);
    r.finish();
    r.poll(m);
    uint8_t u[11];
    copy(u, r.id.vendor_id, 8);
    put_u16(u + 8, 0x1234);
    u[10] = 3; // another board revision
    r.inject(f, frame(f, kAddrBroadcast, kEnterUpdate, u, 11));
    CHECK_EQ(r.poll(m), kDevNone);
    CHECK_EQ(r.poll(m), kDevNone);
    u[10] = 2;
    put_u16(u + 8, 0x1235); // another product
    r.inject(f, frame(f, kAddrBroadcast, kEnterUpdate, u, 11));
    CHECK_EQ(r.poll(m), kDevNone);
    CHECK_EQ(r.poll(m), kDevNone);
    put_u16(u + 8, 0x1234);
    r.inject(f, frame(f, kAddrBroadcast, kEnterUpdate, u, 10)); // too short
    CHECK_EQ(r.poll(m), kDevNone);
    CHECK_EQ(r.poll(m), kDevNone);
    r.inject(f, frame(f, 3, kEnterUpdate | kTypeR, u, 11));
    CHECK_EQ(r.poll(m), kDevNone); // the reply first
    CHECK_EQ(r.tx[0].state, kTxReady);
    CHECK_EQ(r.tx[0].data[2], kStatus);
    CHECK_EQ(r.poll(m), kDevNone); // still waiting for the bus
    r.finish();
    CHECK_EQ(r.poll(m), kDevEnterUpdate);
    CHECK_EQ(r.poll(m), kDevNone); // once
    r.inject(f, frame(f, kAddrBroadcast, kEnterUpdate, u, 11)); // broadcast, no R: at once
    CHECK_EQ(r.poll(m), kDevEnterUpdate);
}

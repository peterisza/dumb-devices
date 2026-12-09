// Host link: COBS framing, CRC, resync, batches, results and events.
#include "check.h"
#include "ddbus/host.h"

#include <string.h>

using namespace ddbus;
using namespace ddbus::link;
using namespace ddbus::hostlink;

namespace {

struct HostRig {
    RxFrame        rx[4];
    TxSlot         tx[4];
    Port           port;
    ControllerLine line;
    Host           host;
    HostIdentity   ident;

    void init() {
        PortConfig c = {&kDefaultTiming, 1, rx, 4, tx, 4};
        port.init(c);
        line.init(&port, 0, 0);
        line.scan_count = 0xFF;
        for (uint8_t a = 0; a < 4; a++) { // devices 0-3 assigned
            for (uint8_t k = 0; k < 8; k++) line.dev[a].id[k] = (uint8_t)(0x10 * a + k);
            line.dev[a].used      = 1;
            line.dev[a].confirmed = 1;
            line.dev[a].advert_len = 23;
            memset(line.dev[a].advert, a, 23);
        }
        for (uint8_t k = 0; k < 8; k++) ident.vendor_id[k] = (uint8_t)(0xA0 + k);
        ident.product_id = 0x0201;
        ident.hw_version = 1;
        ident.fw_version = 7;
        ControllerLine* lines[1] = {&line};
        host.init(lines, 1, &ident);
    }

    void send(const uint8_t* m, uint8_t n) {
        uint8_t f[200];
        uint16_t len = frame(m, n, f);
        host.rx_bytes(f, len);
    }

    // Decodes the next message the controller sent; returns its length or -1.
    uint8_t outbuf[4096];
    uint16_t out_n, out_pos;
    void take() {
        out_n   = host.tx_take(outbuf, sizeof outbuf);
        out_pos = 0;
    }
    int next(uint8_t* m) {
        uint16_t start = out_pos;
        while (out_pos < out_n && outbuf[out_pos] != 0) out_pos++;
        if (out_pos >= out_n) return -1;
        uint8_t raw[200];
        int len = cobs_decode(outbuf + start, (uint16_t)(out_pos - start), raw, sizeof raw);
        out_pos++;
        if (len < 3 || crc16(raw, (uint8_t)(len - 2)) != get_u16(raw + len - 2)) return -2;
        memcpy(m, raw, len - 2);
        return len - 2;
    }
};

uint8_t batch_msg(uint8_t* m, uint16_t id, uint8_t index, bool last, const uint8_t* dev, uint8_t type,
                  const uint8_t* data, uint8_t len) {
    m[0] = kBatchMessage;
    put_u16(m + 1, id);
    m[3] = index;
    m[4] = last ? kBatchLast : 0;
    memcpy(m + 5, dev, 8);
    m[13] = type;
    memcpy(m + 14, data, len);
    return (uint8_t)(14 + len);
}

} // namespace

void test_host() {
    // COBS round trips, including zeros and runs longer than 254 bytes.
    uint32_t s = 99;
    for (int t = 0; t < 2000; t++) {
        uint8_t  in[600], enc[620], dec[600];
        uint16_t n = (uint16_t)(t % 600);
        for (uint16_t i = 0; i < n; i++) {
            s ^= s << 13; s ^= s >> 17; s ^= s << 5;
            in[i] = (t % 3 == 0) ? (uint8_t)(1 + s % 255) : (uint8_t)(s % 4 == 0 ? 0 : s);
        }
        uint16_t e = cobs_encode(in, n, enc);
        bool zero = false;
        for (uint16_t i = 0; i < e; i++) zero |= enc[i] == 0;
        CHECK(!zero);
        CHECK(e <= n + n / 254 + 1);
        int d = cobs_decode(enc, e, dec, sizeof dec);
        CHECK_EQ(d, n);
        CHECK(d == n && memcmp(in, dec, n) == 0);
        if (testcheck::failures()) break;
    }

    static HostRig r;
    r.init();
    uint8_t m[128];

    // Controller info
    uint8_t q = kGetInfo;
    r.send(&q, 1);
    r.take();
    int n = r.next(m);
    CHECK_EQ(n, 20);
    CHECK_EQ(m[0], kControllerInfo);
    CHECK_EQ(m[1], kProtocolVersion);
    CHECK_EQ(m[2], 0xA0);
    CHECK_EQ(get_u16(m + 10), 0x0201);
    CHECK_EQ(m[15], 1);
    CHECK_EQ(get_u16(m + 16), 0); // nothing dropped
    CHECK_EQ(get_u16(m + 18), 0); // no stalls

    // Garbage, a broken frame and a bad CRC are dropped; the next frame still works.
    uint8_t junk[] = {5, 1, 2, 0, 0x42, 0x42, 0x42, 0};
    r.host.rx_bytes(junk, sizeof junk);
    uint8_t f[64];
    uint16_t fl = frame(&q, 1, f);
    f[1] ^= 0x55; // corrupt
    r.host.rx_bytes(f, fl);
    r.send(&q, 1);
    r.take();
    CHECK_EQ(r.next(m), 20);
    CHECK_EQ(r.next(m), -1);
    CHECK(r.host.stats.rx_bad + r.host.stats.rx_bad_crc >= 2);

    // A batch: held until its last message, then released; unknown devices answered at once.
    uint8_t dev0[8], dev1[8], nobody[8] = {9, 9, 9, 9, 9, 9, 9, 9};
    memcpy(dev0, r.line.dev[0].id, 8);
    memcpy(dev1, r.line.dev[1].id, 8);
    uint8_t v = 77;
    r.send(m, batch_msg(m, 0x1234, 0, false, dev0, 0x80 | kTypeR, &v, 1));
    r.send(m, batch_msg(m, 0x1234, 1, false, nobody, 0x80 | kTypeR, &v, 1));
    int held = 0;
    for (uint8_t i = 0; i < kCtrlMaxRequests; i++) held += r.line.req[i].used && r.line.req[i].held;
    CHECK_EQ(held, 1);
    r.take();
    n = r.next(m);
    CHECK_EQ(n, 5); // unknown device: result 3 right away
    CHECK_EQ(m[0], kResult);
    CHECK_EQ(get_u16(m + 1), 0x1234);
    CHECK_EQ(m[3], 1);
    CHECK_EQ(m[4], kResUnknownDevice);
    r.send(m, batch_msg(m, 0x1234, 2, true, dev1, 0x80, &v, 1));
    held = 0;
    for (uint8_t i = 0; i < kCtrlMaxRequests; i++) held += r.line.req[i].used && r.line.req[i].held;
    CHECK_EQ(held, 0);

    // Results arrive through the line's sink: a reply for index 0, sent for index 2.
    CtrlEvent e;
    memset(&e, 0, sizeof e);
    e.type     = kCtrlResult;
    e.result   = kResReply;
    e.tag      = (uint16_t)((0 << 8) | 0);
    e.msg_type = kStatus;
    e.len      = 3;
    e.data[0] = 1; e.data[1] = 2; e.data[2] = 3;
    // find the batch slot the host used
    uint8_t slot = 0;
    for (uint8_t i = 0; i < kHostMaxBatches; i++)
        if (r.host.batch[i].used && r.host.batch[i].id == 0x1234) slot = i;
    e.tag = (uint16_t)(slot << 8);
    r.host.event(0, e);
    e.result = kResSent;
    e.tag    = (uint16_t)((slot << 8) | 2);
    r.host.event(0, e);
    r.take();
    n = r.next(m);
    CHECK_EQ(n, 9);
    CHECK_EQ(m[4], kResReply);
    CHECK_EQ(m[5], kStatus);
    CHECK_EQ(m[8], 3);
    n = r.next(m);
    CHECK_EQ(n, 5);
    CHECK_EQ(m[3], 2);
    CHECK_EQ(m[4], kResSent);
    n = r.next(m);
    CHECK_EQ(n, 3);
    CHECK_EQ(m[0], kBatchDone);
    CHECK_EQ(get_u16(m + 1), 0x1234);
    CHECK(!r.host.batch[slot].used);

    // Busy: no room for more messages.
    for (uint8_t i = 0; i < kCtrlMaxRequests; i++) r.line.req[i].used = 1; // all taken
    r.send(m, batch_msg(m, 7, 0, true, dev0, 0x80, &v, 1));
    r.take();
    n = r.next(m);
    CHECK_EQ(m[0], kResult);
    CHECK_EQ(m[4], kResBusy);
    n = r.next(m);
    CHECK_EQ(m[0], kBatchDone);
    for (uint8_t i = 0; i < kCtrlMaxRequests; i++) r.line.req[i].used = 0;

    // Device list: one entry per assigned device, then "done".
    q = kGetDeviceList;
    r.send(&q, 1);
    r.host.poll(0);
    r.take();
    int entries = 0;
    while ((n = r.next(m)) > 0 && m[0] == kDeviceAppeared) {
        CHECK_EQ(n, 10 + 23);
        CHECK_EQ(m[10], m[1] / 0x10); // advert filled with the address
        entries++;
    }
    CHECK_EQ(entries, 4);
    CHECK_EQ(m[0], kDeviceListDone);

    // Events: device message and line problem.
    memset(&e, 0, sizeof e);
    e.type     = kCtrlDeviceMessage;
    memcpy(e.device_id, dev1, 8);
    e.msg_type = kStatus | kTypeR;
    e.len      = 2;
    r.host.event(0, e);
    e.type   = kCtrlLineProblem;
    e.detail = kLineStuckLow;
    r.host.event(0, e);
    r.take();
    n = r.next(m);
    CHECK_EQ(n, 12);
    CHECK_EQ(m[0], kDeviceMessage);
    CHECK_EQ(m[9], kStatus | kTypeR);
    n = r.next(m);
    CHECK_EQ(n, 3);
    CHECK_EQ(m[0], kLineProblem);
    CHECK_EQ(m[2], 2);

    // Broadcast with result (firmware data): one on the line, one waiting, then busy.
    uint8_t bm[64];
    bm[0] = kBroadcastResult;
    bm[3] = kFirmwareData;
    memset(bm + 4, 0xAB, 51);
    for (uint16_t id = 0x501; id <= 0x503; id++) {
        put_u16(bm + 1, id);
        r.send(bm, 55);
    }
    r.take();
    n = r.next(m);
    CHECK_EQ(n, 5);
    CHECK_EQ(m[0], kResult);
    CHECK_EQ(get_u16(m + 1), 0x503);
    CHECK_EQ(m[4], kResBusy);
    CHECK_EQ(r.next(m), 3); // batch done 0x503
    CHECK_EQ(r.next(m), -1);
    CHECK_EQ(r.line.bcast_tag, 0x501);
    CHECK_EQ(r.host.bnext_id, 0x502);
    for (uint16_t id = 0x501; id <= 0x502; id++) {
        r.host.poll(1000 + id); // the line builds the frame
        TxSlot* bs = 0;
        for (uint8_t i = 0; i < 4; i++)
            if (r.tx[i].state == kTxReady && r.tx[i].data[1] == kAddrBroadcast) bs = &r.tx[i];
        CHECK(bs != 0);
        if (!bs) break;
        CHECK_EQ(bs->len, 56);
        CHECK_EQ(bs->data[2], kFirmwareData);
        CHECK_EQ(bs->data[3], 0xAB);
        r.take();
        CHECK_EQ(r.next(m), -1); // nothing until it is out
        bs->state = kTxDone;      // the MAC sent it
        r.host.poll(1001 + id);
        r.take();
        n = r.next(m);
        CHECK_EQ(n, 5);
        CHECK_EQ(get_u16(m + 1), id);
        CHECK_EQ(m[4], kResSent);
        n = r.next(m);
        CHECK_EQ(m[0], kBatchDone);
        CHECK_EQ(get_u16(m + 1), id);
    }
    CHECK_EQ(r.host.bres_lines, 0);
    CHECK_EQ(r.host.bnext_used, 0);
}

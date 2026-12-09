#include "ddbus/controller.h"

namespace ddbus {

using namespace link;

constexpr uint8_t kScanDone      = 0xFF;
constexpr uint8_t kScanMin = 2;    // identify frames at least, and until one finds nobody new
constexpr uint8_t kTagRequest    = 0x80; // slot tag: kTagRequest | group (frame of messages)
constexpr uint8_t kTagLegacy     = 0x40; // slot tags of the other frames
constexpr uint8_t kTagIdentify   = 0x41;
constexpr uint8_t kTagAssign     = 0x42;
constexpr uint8_t kTagBroadcast  = 0x43;
// Yielding: the controller sends whenever it has something (3 ms access beats
// the devices' 6 ms). Once the bus has been in use for 200 ms without a 50 ms
// idle gap, it stops starting new frames until the bus has been idle for
// 50 ms (longer than the first wait of an unsolicited frame, 30 + 16 ms), so
// pending device statuses get the bus, but for at most 200 ms, so a stream of
// unsolicited frames (32 devices advertising) cannot starve it. A single
// command, or a whole scene, never gets near 200 ms. Acks are never held.
constexpr uint32_t kQuietGapMs   = 50;
constexpr uint32_t kBusHoldMs    = 200;
constexpr uint32_t kYieldMs      = 200;

static inline bool due(uint32_t now, uint32_t at) { return (int32_t)(now - at) >= 0; }

void ControllerLine::init(Port* p, uint32_t now_ms, uint32_t poll_period) {
    port = p;
    for (uint8_t i = 0; i < kMaxDevices; i++) {
        dev[i].used       = 0;
        dev[i].confirmed  = 0;
        dev[i].advert_len = 0;
        ack_num[i]        = 0;
    }
    for (uint8_t i = 0; i < kCtrlMaxRequests; i++) {
        req[i].used = 0;
        req[i].held = 0;
    }
    ev_r = ev_n = 0;
    sink.fn     = 0;
    sink.ctx    = 0;
    sink.line   = 0;
    ev_staged   = 0;
    bcast_state = 0;
    bcast_report = 0;
    bcast_tag   = 0;
    group_next  = 0;
    assign_n       = 0;
    ack_due        = 0;
    scan_count    = 0; // identify scans first
    scan_new       = 0;
    id_state       = 0;
    id_gap         = 0;
    assign_state   = 0;
    assign_gap     = 0;
    assign_frame_n = 0;
    last_line      = kLineOk;
    poll_next      = 0;
    seq_next       = 0;
    poll_period_ms = poll_period;
    now            = now_ms;
    poll_at        = now_ms + 1000;
    bus_since_ms   = now_ms;
    yield_from     = 0;
#if DDBUS_LEGACY
    legacy_state    = 0;
    legacy_len      = 0;
    legacy_tag      = 0;
    legacy_next_len = 0;
    legacy_next_tag = 0;
#endif
}

CtrlEvent* ControllerLine::push(uint8_t type) {
    CtrlEvent* e;
    if (sink.fn) { // deliver the previous event, stage this one in ev[0]
        flush();
        e         = &ev[0];
        ev_staged = 1;
    } else {
        if (ev_n == kCtrlMaxEvents) { // full: drop the oldest
            ev_r = (uint8_t)((ev_r + 1) % kCtrlMaxEvents);
            ev_n--;
        }
        e = &ev[(ev_r + ev_n) % kCtrlMaxEvents];
        ev_n++;
    }
    e->type     = type;
    e->result   = 0;
    e->detail   = 0;
    e->addr     = 0;
    e->tag      = 0;
    e->msg_type = 0;
    e->len      = 0;
    for (uint8_t i = 0; i < 8; i++) e->device_id[i] = 0;
    return e;
}

void ControllerLine::flush() {
    if (sink.fn && ev_staged) {
        ev_staged = 0;
        sink.fn(sink.ctx, sink.line, ev[0]);
    }
}

int8_t ControllerLine::find(const uint8_t id[8]) const {
    for (uint8_t a = 0; a < kMaxDevices; a++)
        if (dev[a].used && equal(dev[a].id, id, 8)) return (int8_t)a;
    return -1;
}

uint8_t ControllerLine::device_count() const {
    uint8_t n = 0;
    for (uint8_t a = 0; a < kMaxDevices; a++) n = (uint8_t)(n + dev[a].used);
    return n;
}

int8_t ControllerLine::free_addr() const {
    for (uint8_t a = 0; a < kMaxDevices; a++) {
        if (dev[a].used) continue;
        bool taken = false;
        for (uint8_t i = 0; i < assign_frame_n; i++)
            if (assign_addr[i] == a) taken = true;
        if (!taken) return (int8_t)a;
    }
    return -1;
}

// The request for addr that waits for its reply (at most one per device).
int8_t ControllerLine::request_for(uint8_t addr) const {
    for (uint8_t i = 0; i < kCtrlMaxRequests; i++)
        if (req[i].used && req[i].sent && req[i].addr == addr) return (int8_t)i;
    return -1;
}

bool ControllerLine::queue_assign(const uint8_t id[8]) {
    for (uint8_t i = 0; i < assign_n; i++)
        if (equal(assign_q[i], id, 8)) return false;
    for (uint8_t i = 0; i < assign_frame_n; i++)
        if (equal(assign_frame[i], id, 8)) return false;
    if (assign_n == kCtrlAssignQueue) return false; // it advertises again later
    copy(assign_q[assign_n++], id, 8);
    return true;
}

// The device at addr is gone from that address (restart or lost address).
void ControllerLine::forget(uint8_t addr) {
    dev[addr].used      = 0;
    dev[addr].confirmed = 0;
    ack_due &= ~(1UL << addr);
    for (uint8_t i = 0; i < kCtrlMaxRequests; i++) {
        CtrlRequest& r = req[i];
        if (!r.used || r.addr != addr) continue;
        if (!r.internal) {
            CtrlEvent* e = push(kCtrlResult);
            e->result    = kResNoReply;
            e->tag       = r.tag;
            e->addr      = addr;
            copy(e->device_id, dev[addr].id, 8);
        }
        r.used = 0;
    }
}

void ControllerLine::add_internal(uint8_t addr, uint8_t kind, uint8_t type) {
    for (uint8_t i = 0; i < kCtrlMaxRequests; i++)
        if (req[i].used && req[i].addr == addr && req[i].internal == kind) return;
    for (uint8_t i = 0; i < kCtrlMaxRequests; i++) {
        CtrlRequest& r = req[i];
        if (r.used) continue;
        r.used = 1; r.internal = kind; r.addr = addr; r.type = type; r.held = 0;
        r.len = 0; r.attempts = 0; r.sent = 0; r.on_bus = 0; r.gap = 0; r.tag = 0;
        r.seq = seq_next++;
        return;
    }
}

void ControllerLine::handle_rx(const Message& m) {
    uint8_t src = m.addr;

    if (src == kAddrUnassigned) {
        if (m.type != kAdvertisement || m.len < 9) return;
        const uint8_t* id = m.data + 1;
        int8_t         a  = find(id);
        if (a >= 0) {
            if (dev[a].confirmed) { // it restarted or lost its address: outputs are off
                CtrlEvent* e = push(kCtrlDeviceRestarted);
                e->addr      = (uint8_t)a;
                copy(e->device_id, id, 8);
            }
            forget((uint8_t)a);
        }
        if (queue_assign(id) && scan_count != kScanDone) scan_new = 1;
        return;
    }

    uint8_t a = (uint8_t)(src & 0x1F);

    if (m.type == kAdvertisement && m.len >= 9) {
        const uint8_t* id = m.data + 1;
        if (dev[a].used && !equal(dev[a].id, id, 8)) {
            queue_assign(id); // two devices claim one address: move this one
            return;
        }
        int8_t old = find(id);
        if (old >= 0 && old != (int8_t)a) forget((uint8_t)old); // it moved
        dev[a].advert_len = m.len > kCtrlAdvertMax ? kCtrlAdvertMax : m.len;
        copy(dev[a].advert, m.data, dev[a].advert_len);
        int8_t q = request_for(a);
        if (q >= 0 && (req[q].type & ~kTypeR) == kIdentify && req[q].internal) {
            req[q].used = 0;
        } else if (q >= 0 && (req[q].type & ~kTypeR) == kIdentify) {
            CtrlEvent* e = push(kCtrlResult);
            e->result    = kResReply;
            e->tag       = req[q].tag;
            e->addr      = a;
            e->msg_type  = kAdvertisement;
            e->len       = m.len;
            copy(e->data, m.data, m.len);
            copy(e->device_id, id, 8);
            req[q].used = 0;
        }
        if (!dev[a].used || !dev[a].confirmed) {
            copy(dev[a].id, id, 8);
            dev[a].used      = 1;
            dev[a].confirmed = 1;
            if (scan_count != kScanDone) scan_new = 1;
            CtrlEvent* e = push(kCtrlDeviceAppeared);
            e->addr      = a;
            e->msg_type  = kAdvertisement;
            e->len       = m.len;
            copy(e->data, m.data, m.len);
            copy(e->device_id, id, 8);
            add_internal(a, 1, kGetStatus | kTypeR); // learn its state (section 9, step 5)
        }
        return;
    }

    if (m.type == kStatus && m.reply) { // unsolicited status: ack it
        ack_due |= 1UL << a;
        ack_num[a] = m.len ? m.data[0] : 0;
    }

    int8_t q = (!m.reply && m.type == kStatus) ? request_for(a) : -1;
    if (q >= 0 && !req[q].internal) {
        CtrlEvent* e = push(kCtrlResult);
        e->result    = kResReply;
        e->tag       = req[q].tag;
        e->addr      = a;
        e->msg_type  = m.type;
        e->len       = m.len;
        copy(e->data, m.data, m.len);
        copy(e->device_id, dev[a].id, 8);
        req[q].used = 0;
        return;
    }
    if (q >= 0) req[q].used = 0; // answered status poll: reported as a device message
    if (!dev[a].used) return;    // unknown address: identify scans will find it
    CtrlEvent* e = push(kCtrlDeviceMessage);
    e->addr      = a;
    e->msg_type  = (uint8_t)(m.type | (m.reply ? kTypeR : 0));
    e->len       = m.len;
    copy(e->data, m.data, m.len);
    copy(e->device_id, dev[a].id, 8);
}

// Types that may go in packed and multicast frames (bus-protocol.md, section 5).
static bool groupable(uint8_t type) {
    uint8_t t = (uint8_t)(type & ~kTypeR);
    return (t & kTypeProduct) || t == kGetStatus || t == kReset || t == kAllOff;
}

// A request may go out now: not held, and the device has no older message
// (waiting for its reply, or still to be sent).
bool ControllerLine::ready(uint8_t i) const {
    const CtrlRequest& r = req[i];
    if (!r.used || r.sent || r.held) return false;
    for (uint8_t j = 0; j < kCtrlMaxRequests; j++)
        if (j != i && req[j].used && req[j].addr == r.addr && (req[j].sent || (int16_t)(req[j].seq - r.seq) < 0))
            return false;
    return true;
}

// Builds the next frame to send into s, from what is waiting now. False when
// nothing is. Order: the legacy frame, an identify scan, an assign frame, a
// broadcast, then messages (the oldest ready one leads, the others join it).
bool ControllerLine::next_frame(TxSlot* s, uint8_t& tag) {
    uint8_t n = 0;
    tag       = 0;
#if DDBUS_LEGACY
    if (legacy_state == 1) {
        copy(s->data, legacy_data, legacy_len);
        s->len       = legacy_len;
        tag          = kTagLegacy;
        legacy_state = 3;
        return true;
    }
#endif
    if (scan_count != kScanDone) { // scanning: identify frames only, one at a time
        if (id_state != 0) return false;
        s->len   = build(s->data, kAddrBroadcast, kIdentify | kTypeR, 0, 0);
        tag      = kTagIdentify;
        id_state = 1;
        scan_new = 0;
        return true;
    }
    if (assign_state == 0 && assign_n) { // addresses for advertisers, up to 6 per frame
        assign_frame_n = 0;
        while (assign_n && assign_frame_n < 6) {
            int8_t a = free_addr();
            if (a < 0) {
                CtrlEvent* e = push(kCtrlLineFull);
                copy(e->device_id, assign_q[0], 8);
            } else {
                copy(assign_frame[assign_frame_n], assign_q[0], 8);
                assign_addr[assign_frame_n++] = (uint8_t)a;
                copy(dev[a].id, assign_q[0], 8); // reserved until it replies
                dev[a].used       = 1;
                dev[a].confirmed  = 0;
                dev[a].advert_len = 0;
            }
            for (uint8_t i = 1; i < assign_n; i++) copy(assign_q[i - 1], assign_q[i], 8);
            assign_n--;
        }
        if (assign_frame_n) assign_state = 1;
    }
    if (assign_state == 1) {
        uint8_t  d[kBitmapSize + 6 * 8];
        uint32_t bitmap = 0;
        uint8_t  k      = 0;
        for (uint8_t a = 0; a < kMaxDevices; a++) // ascending address order
            for (uint8_t i = 0; i < assign_frame_n; i++)
                if (assign_addr[i] == a) {
                    bitmap |= 1UL << a;
                    copy(d + kBitmapSize + 8 * k++, assign_frame[i], 8);
                }
        put_u32(d, bitmap);
        s->len       = build(s->data, kAddrBroadcast, kAssign | kTypeR, d, (uint8_t)(kBitmapSize + 8 * k));
        tag          = kTagAssign;
        assign_state = 2;
        return true;
    }
    if (bcast_state == 1) {
        s->len      = build(s->data, kAddrBroadcast, bcast_type, bcast_data, bcast_len);
        tag         = kTagBroadcast;
        bcast_state = 2;
        return true;
    }

    // Messages: the oldest ready one leads; ready ones of the same type and
    // length join it (one per device: a ready request is its device's oldest).
    int8_t q = -1;
    for (uint8_t i = 0; i < kCtrlMaxRequests; i++)
        if (ready(i) && (q < 0 || (int16_t)(req[i].seq - req[q].seq) < 0)) q = (int8_t)i;
    if (q < 0) return false;
    const CtrlRequest& r = req[q];
    uint32_t same = 1UL << q, pack = 1UL << q; // identical payloads / equal lengths
    uint8_t  n_same = 1, n_pack = 1;
    if (groupable(r.type) && r.len + kBitmapSize <= kMaxData) {
        uint16_t bytes = r.len;
        for (uint8_t j = 0; j < kCtrlMaxRequests; j++) {
            const CtrlRequest& o = req[j];
            if (j == q || !ready(j) || o.type != r.type || o.len != r.len) continue;
            if (equal(o.data, r.data, r.len)) {
                same |= 1UL << j;
                n_same++;
            }
            if (bytes + r.len + kBitmapSize <= kMaxData) {
                pack |= 1UL << j;
                n_pack++;
                bytes = (uint16_t)(bytes + r.len);
            }
        }
    }
    uint32_t mask   = 1UL << q;
    uint32_t bitmap = 0;
    if (n_same >= 2) { // one shared payload
        mask = same;
        for (uint8_t j = 0; j < kCtrlMaxRequests; j++)
            if ((mask >> j) & 1) bitmap |= 1UL << req[j].addr;
        n = build_multicast(s->data, bitmap, r.type, r.data, r.len);
    } else if (n_pack >= 2) { // one entry per device, ascending address order
        mask = pack;
        uint8_t entries[kMaxData];
        uint8_t k = 0;
        for (uint8_t a = 0; a < kMaxDevices; a++)
            for (uint8_t j = 0; j < kCtrlMaxRequests; j++)
                if (((mask >> j) & 1) && req[j].addr == a) {
                    bitmap |= 1UL << a;
                    copy(entries + k * r.len, req[j].data, r.len);
                    k++;
                }
        n = build_packed(s->data, bitmap, r.type, entries, r.len);
    } else {
        n = build(s->data, r.addr, r.type, r.data, r.len);
    }
    for (uint8_t j = 0; j < kCtrlMaxRequests; j++)
        if ((mask >> j) & 1) {
            req[j].sent   = 1;
            req[j].on_bus = 0;
        }
    uint8_t g     = group_next;
    group_next    = (uint8_t)((group_next + 1) % kCtrlMaxRequests);
    group_mask[g] = mask;
    tag           = (uint8_t)(kTagRequest | g);
    s->len        = n; // set by tx_commit as well
    return true;
}

// Commits frames while TX slots are free. True when nothing is left to send.
bool ControllerLine::feed() {
    Mac& mac = port->mac;
    for (;;) {
        TxSlot* s = mac.tx_free_slot();
        if (!s) return false;
        uint8_t tag;
        if (!next_frame(s, tag)) return true;
        uint8_t access = kAccessController;
#if DDBUS_LEGACY
        if (tag == kTagLegacy) access = kAccessLegacy;
#endif
        mac.tx_commit(s, s->len, access, tag);
    }
}

// Request i got no reply: send it again, or give up after the attempts.
void ControllerLine::missing(uint8_t i) {
    CtrlRequest& r = req[i];
    r.sent   = 0;
    r.on_bus = 0;
    if (++r.attempts < kCtrlRetries) return;
    r.used = 0;
    if (r.internal == 2) { // never answered from the assigned address: free it
        if (!dev[r.addr].confirmed) dev[r.addr].used = 0;
        return;
    }
    CtrlEvent* e = push(r.internal ? kCtrlDeviceMissing : kCtrlResult);
    e->result    = kResNoReply;
    e->tag       = r.tag;
    e->addr      = r.addr;
    copy(e->device_id, dev[r.addr].id, 8);
}

// A reply counts as missing once the bus has been idle for 30 ms after its
// frame went out: the port counts those gaps (stream_ends). The identify scan
// and the assign frame are judged the same way.
void ControllerLine::settle() {
    uint8_t gaps = port->stream_ends();
    for (uint8_t i = 0; i < kCtrlMaxRequests; i++)
        if (req[i].used && req[i].sent && req[i].on_bus && req[i].gap != gaps) missing(i);

    if (id_state == 2 && id_gap != gaps) { // the scan's advertisements are in
        id_state = 0;
        if (scan_count != kScanDone) {
            scan_count++;
            if (scan_count >= kScanMin && !scan_new) scan_count = kScanDone;
        }
    }
    if (assign_state == 3 && assign_gap != gaps) {
        // Assigned devices whose reply was lost: ask them at their new address.
        for (uint8_t i = 0; i < assign_frame_n; i++) {
            uint8_t a = assign_addr[i];
            if (dev[a].used && !dev[a].confirmed && equal(dev[a].id, assign_frame[i], 8))
                add_internal(a, 2, kIdentify | kTypeR);
        }
        assign_frame_n = 0;
        assign_state   = 0;
    }
}

bool ControllerLine::poll(uint32_t now_ms, CtrlEvent& out) {
    now      = now_ms;
    Mac& mac = port->mac;

    // Finished frames. Messages without R are done once sent; the others wait
    // for their reply from here on.
    for (uint8_t i = 0; i < mac.tx_count; i++) {
        TxSlot& s = mac.tx[i];
        if (s.state != kTxDone && s.state != kTxFailed) continue;
        bool    done = s.state == kTxDone;
        uint8_t gaps = port->stream_ends();
#if DDBUS_LEGACY
        if (s.tag == kTagLegacy) {
            // Sent, or replaced by a newer frame that arrived meanwhile: either way done.
            // After collisions without a newer frame, it goes again.
            legacy_state = 1;
            if (done || legacy_next_len) {
                CtrlEvent* e = push(kCtrlLegacyDone);
                e->result    = kResSent;
                e->tag       = legacy_tag;
                legacy_state = 0;
            }
            if (legacy_next_len) {
                copy(legacy_data, legacy_next, legacy_next_len);
                legacy_len      = legacy_next_len;
                legacy_tag      = legacy_next_tag;
                legacy_next_len = 0;
                legacy_state    = 1;
            }
        }
#endif
        if (s.tag == kTagIdentify) {
            id_state = done ? 2 : 0;
            id_gap   = gaps;
        } else if (s.tag == kTagAssign) {
            assign_state = done ? 3 : 1;
            assign_gap   = gaps;
        } else if (s.tag == kTagBroadcast) {
            bcast_state = done ? 0 : 1;
            if (done && bcast_report) {
                bcast_report = 0;
                CtrlEvent* e = push(kCtrlBroadcastDone);
                e->result    = kResSent;
                e->tag       = bcast_tag;
            }
        } else if (s.tag & kTagRequest) {
            uint32_t mask = group_mask[s.tag & 0x7F];
            for (uint8_t j = 0; j < kCtrlMaxRequests; j++) {
                CtrlRequest& r = req[j];
                if (!((mask >> j) & 1) || !r.used || !r.sent) continue;
                if (!done) { // collisions: send it again
                    r.sent = 0;
                    continue;
                }
                if (r.type & kTypeR) {
                    r.on_bus = 1;
                    r.gap    = gaps;
                    continue;
                }
                CtrlEvent* e = push(kCtrlResult); // no reply requested: done once sent
                e->result    = kResSent;
                e->tag       = r.tag;
                e->addr      = r.addr;
                copy(e->device_id, dev[r.addr].id, 8);
                r.used = 0;
            }
        }
        mac.tx_release(&s);
    }

    // Received frames.
    const RxFrame* f;
    while ((f = mac.rx_peek()) != 0) {
        Message m;
        if (rx_controller(f->data, f->len, m) == kOk) handle_rx(m);
        mac.rx_release();
    }

    if (port->line_state() != last_line) {
        last_line    = port->line_state();
        CtrlEvent* e = push(kCtrlLineProblem);
        e->detail    = last_line;
    }

    // Acks go out at once.
    while (ack_due) {
        TxSlot* s = mac.tx_free_slot();
        if (!s) break;
        uint8_t a = 0;
        while (!((ack_due >> a) & 1)) a++;
        ack_due &= ~(1UL << a);
        mac.tx_commit(s, build(s->data, a, kAck, &ack_num[a], 1), kAccessController, 0);
    }

    // Status polling: every device about once per poll period.
    uint8_t count = device_count();
    if (poll_period_ms && count && due(now, poll_at)) {
        poll_at = now + poll_period_ms / count;
        for (uint8_t k = 0; k < kMaxDevices; k++) {
            uint8_t a = (uint8_t)((poll_next + k) % kMaxDevices);
            if (!dev[a].used || !dev[a].confirmed) continue;
            poll_next = (uint8_t)(a + 1);
            bool pending = false;
            for (uint8_t i = 0; i < kCtrlMaxRequests; i++)
                if (req[i].used && req[i].addr == a) pending = true;
            if (!pending) add_internal(a, 1, kGetStatus | kTypeR);
            break;
        }
    }

    settle();

    // Send what is waiting, unless yielding to the devices (see kBusHoldMs).
    if (port->idle_ticks() >= ms(kQuietGapMs)) {
        bus_since_ms = now;
        yield_from   = 0;
    }
    if (!yield_from && due(now, bus_since_ms + kBusHoldMs)) yield_from = now ? now : 1;
    if (yield_from && due(now, yield_from + kYieldMs)) {
        bus_since_ms = now; // yielded long enough: hold the bus again
        yield_from   = 0;
    }
    if (!yield_from) feed();

    flush();
    if (sink.fn || !ev_n) return false;
    out  = ev[ev_r];
    ev_r = (uint8_t)((ev_r + 1) % kCtrlMaxEvents);
    ev_n--;
    return true;
}

SubmitStatus ControllerLine::submit(const uint8_t device_id[8], uint8_t type, const uint8_t* data,
                                    uint8_t len, uint16_t tag, bool held) {
    int8_t a = find(device_id);
    if (a < 0) return kSubmitUnknown;
    if (len > kMaxData) len = kMaxData;
    for (uint8_t i = 0; i < kCtrlMaxRequests; i++) {
        CtrlRequest& r = req[i];
        if (r.used) continue;
        r.used     = 1;
        r.internal = 0;
        r.addr     = (uint8_t)a;
        r.type     = type;
        r.len      = len;
        r.attempts = 0;
        r.sent     = 0;
        r.on_bus   = 0;
        r.gap      = 0;
        r.held     = held ? 1 : 0;
        r.tag      = tag;
        r.seq      = seq_next++;
        copy(r.data, data, len);
        return kSubmitOk;
    }
    return kSubmitFull;
}

void ControllerLine::release(uint16_t mask, uint16_t value) {
    for (uint8_t i = 0; i < kCtrlMaxRequests; i++)
        if (req[i].used && req[i].held && (req[i].tag & mask) == value) req[i].held = 0;
}

bool ControllerLine::broadcast(uint8_t type, const uint8_t* data, uint8_t len, bool report, uint16_t tag) {
    if (bcast_state != 0 || len > kMaxData) return false;
    bcast_report = report ? 1 : 0;
    bcast_tag    = tag;
    bcast_type  = (uint8_t)(type & ~kTypeR);
    bcast_len   = len;
    copy(bcast_data, data, len);
    bcast_state = 1;
    return true;
}

#if DDBUS_LEGACY
bool ControllerLine::legacy(const uint8_t* frame, uint8_t len, uint16_t tag) {
    if (len < 5 || len > kMaxFrame || frame[0] >= kLenOffset) return false;
    if (legacy_state >= 2) { // one is going out: this one follows it
        if (legacy_next_len) { // replaces an earlier follower
            CtrlEvent* e = push(kCtrlLegacyDone);
            e->result    = kResSent;
            e->tag       = legacy_next_tag;
            flush();
        }
        copy(legacy_next, frame, len);
        legacy_next_len = len;
        legacy_next_tag = tag;
        return true;
    }
    if (legacy_state == 1) { // still waiting: the new frame covers it
        CtrlEvent* e = push(kCtrlLegacyDone);
        e->result    = kResSent;
        e->tag       = legacy_tag;
        flush();
    }
    copy(legacy_data, frame, len);
    legacy_len   = len;
    legacy_tag   = tag;
    legacy_state = 1;
    return true;
}
#endif

uint8_t ControllerLine::free_requests() const {
    uint8_t n = 0;
    for (uint8_t i = 0; i < kCtrlMaxRequests; i++) n = (uint8_t)(n + !req[i].used);
    return n;
}

} // namespace ddbus

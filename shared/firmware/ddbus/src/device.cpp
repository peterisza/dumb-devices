#include "ddbus/device.h"

namespace ddbus {

using namespace link;

enum : uint8_t { kReplyNone = 0, kReplyStatus = 1, kReplyAdvert = 2 };
enum : uint8_t { kKindNone = 0, kKindReply = 1, kKindUnsol = 2, kKindAdvert = 3, kKindOther = 4 };

constexpr uint8_t  kResponseAttempts = 3;
constexpr uint32_t kAdvMaxMs         = 60000;
constexpr uint32_t kStickyMs         = 60000;

static inline bool due(uint32_t now, uint32_t at) { return (int32_t)(now - at) >= 0; }

void device_id_from_uid(const uint8_t* uid, uint8_t n, uint8_t out[8]) {
    // 64-bit state in two 32-bit halves: GCC turns 64-bit shift-and-add chains
    // back into a multiply, which needs libgcc on the Cortex-M0+.
    uint32_t hi = 0xCBF29CE4u, lo = 0x84222325u; // FNV offset basis
    for (uint8_t i = 0; i < n; i++) {
        lo ^= uid[i];
        // h *= 0x100000001B3 = 2^40 + 0x1B3: (h << 40) + h * 0x1B3 (mod 2^64)
        uint32_t a  = lo >> 16, b = lo & 0xFFFF;
        uint32_t t1 = b * 0x1B3u, t2 = a * 0x1B3u; // each < 2^25
        uint32_t pl = t1 + (t2 << 16);
        uint32_t ph = (t2 >> 16) + (pl < t1 ? 1u : 0u) + hi * 0x1B3u;
        hi          = ph + (lo << 8); // + (h << 40)
        lo          = pl;
    }
    for (uint8_t i = 0; i < 4; i++) {
        out[i]     = (uint8_t)lo;
        out[i + 4] = (uint8_t)hi;
        lo >>= 8;
        hi >>= 8;
    }
}

void Device::init(Port* p, const Identity* identity, uint8_t* status_bytes, uint8_t n,
                  uint32_t now_ms) {
    port            = p;
    id              = identity;
    status          = status_bytes;
    status_len      = n;
    status_num      = 0;
    reply           = kReplyNone;
    unsol           = 0;
    wait_ack        = 0;
    attempts        = 0;
    slot_kind       = kKindNone;
    hold_rx         = 0;
    debug           = 0;
    warning         = 0;
    warning_changed = 0;
    update          = 0;
    seen_short      = p->mac.short_count;
    seen_stuck      = p->mac.stuck_count;
    warning_until   = 0;
    rng             = seed_from_id(identity->device_id) ^ 0xA5A5A5A5u;
    if (!rng) rng = 1;
    unassign(now_ms);
}

void Device::unassign(uint32_t now) {
    addr         = -1;
    unsol        = 0;
    wait_ack     = 0;
    reply        = kReplyNone;
    adv_interval = 1000;
    adv_next     = now + 500 + rng_range(rng, 2500); // first advertisement after 0.5-3 s
    TxSlot* s    = &port->mac.tx[0];
    if (s->state == kTxReady) port->mac.tx_cancel(s);
}

void Device::state_changed() {
    status_num++;
    if (reply != kReplyStatus) { // a due reply carries the new state anyway
        unsol    = 1;
        wait_ack = 0;
        attempts = 0;
        TxSlot* s = &port->mac.tx[0];
        if (slot_kind == kKindUnsol && s->state == kTxReady) port->mac.tx_cancel(s); // rebuilt with the new state
    }
}

void Device::fail_attempt() {
    if (++attempts >= kResponseAttempts) unsol = 0; // next change or poll catches up
}

DeviceEvent Device::handle(const Message& m, uint32_t now) {
    if (m.type & kTypeProduct) {
        if (m.reply) reply = kReplyStatus;
        return kDevCommand;
    }
    // if/else instead of switch: no jump-table helper from libgcc on Cortex-M0+
    uint8_t type = m.type;
    if (type == kIdentify) {
        reply = kReplyAdvert; // the advertising schedule continues unchanged
        return kDevNone;
    }
    if (type == kAssign) {
        if (m.len < kBitmapSize) return kDevNone;
        uint32_t bitmap = get_u32(m.data);
        uint8_t  count  = popcount32(bitmap);
        if (m.len != kBitmapSize + 8u * count) return kDevNone; // invalid frame
        const uint8_t* ids  = m.data + kBitmapSize;
        int8_t         take = -1;
        bool           lose = false;
        for (uint8_t a = 0; a < kMaxDevices; a++) {
            if (!((bitmap >> a) & 1)) continue;
            if (equal(ids, id->device_id, 8))
                take = (int8_t)a;
            else if ((int8_t)a == addr)
                lose = true;
            ids += 8;
        }
        if (take >= 0) {
            addr  = take;
            reply = kReplyAdvert;
            return kDevNone;
        }
        if (lose) {
            unassign(now);
            return kDevAllOff; // exactly as after a restart: outputs off
        }
        return kDevNone;
    }
    if (type == kReset) {
        unassign(now);
        return kDevReset;
    }
    if (type == kAllOff) {
        if (m.reply) reply = kReplyStatus;
        return kDevAllOff;
    }
    if (type == kDebugOnOff) {
        debug = (m.len && m.data[0]) ? 1 : 0;
        if (m.reply) reply = kReplyStatus;
        return kDevDebug;
    }
    if (type == kEnterUpdate) {
        // Only for this vendor ID, product ID and hardware version (bus-protocol.md section 13).
        if (m.len < 11 || !equal(m.data, id->vendor_id, 8) || get_u16(m.data + 8) != id->product_id ||
            m.data[10] != id->hw_version)
            return kDevNone;
        if (m.reply) reply = kReplyStatus; // sent before the restart
        update = 1;
        return kDevNone;
    }
    if (type == kAck) {
        if (m.len >= 1 && m.data[0] == status_num && unsol) {
            unsol    = 0;
            wait_ack = 0;
            attempts = 0;
            TxSlot* s = &port->mac.tx[0];
            if (slot_kind == kKindUnsol && s->state == kTxReady) port->mac.tx_cancel(s); // already delivered
        }
        return kDevNone;
    }
    // get status and unknown types: a status if R is set
    if (m.reply) reply = kReplyStatus;
    return kDevNone;
}

void Device::build_status(TxSlot* s, bool with_r, uint8_t access) {
    uint8_t* f = s->data;
    f[1]       = (uint8_t)(kAddrBackward | addr);
    f[2]       = (uint8_t)(kStatus | (with_r ? kTypeR : 0));
    f[3]       = status_num;
    copy(f + 4, status, status_len);
    port->mac.tx_commit(s, seal(f, (uint8_t)(4 + status_len)), access, 0);
}

void Device::build_advert(TxSlot* s, uint8_t access) {
    uint8_t* f = s->data;
    f[1]       = addr < 0 ? kAddrUnassigned : (uint8_t)(kAddrBackward | addr);
    f[2]       = kAdvertisement;
    uint8_t* p = f + kHeader;
    *p++       = kProtocolVersion;
    copy(p, id->device_id, 8);
    p += 8;
    copy(p, id->vendor_id, 8);
    p += 8;
    put_u16(p, id->product_id);
    p += 2;
    *p++ = id->hw_version;
    put_u16(p, id->fw_version);
    p += 2;
    *p++         = status_len ? status[0] : 0; // error code
    uint8_t name = id->name_len > 24 ? 24 : id->name_len;
    copy(p, (const uint8_t*)id->name, name);
    p += name;
    port->mac.tx_commit(s, seal(f, (uint8_t)(p - f)), access, 0);
}

void Device::build_next(uint32_t now) {
    TxSlot* s = &port->mac.tx[0];
    if (reply == kReplyAdvert) {
        build_advert(s, kAccessReply);
        slot_kind = kKindReply;
        reply     = kReplyNone;
    } else if (reply == kReplyStatus) {
        reply = kReplyNone;
        if (addr >= 0) { // unassigned devices have no address to reply from
            build_status(s, false, kAccessReply);
            slot_kind = kKindReply;
        }
    } else if (unsol && !wait_ack && addr >= 0) {
        build_status(s, true, kAccessUnsolicited);
        slot_kind = kKindUnsol;
        sent_num  = status_num;
    } else if (addr < 0 && due(now, adv_next)) {
        build_advert(s, kAccessUnsolicited);
        slot_kind    = kKindAdvert;
        adv_next     = now + adv_interval;
        adv_interval = adv_interval * 2 > kAdvMaxMs ? kAdvMaxMs : adv_interval * 2;
    }
}

DeviceEvent Device::poll(uint32_t now, Message& m) {
    Mac&    mac = port->mac;
    TxSlot* s   = &mac.tx[0];

    if (hold_rx) {
        mac.rx_release();
        hold_rx = 0;
    }

    // Result of our last frame.
    uint8_t st = s->state;
    if (st == kTxDone || st == kTxFailed) {
        if (slot_kind == kKindUnsol) {
            if (st == kTxDone && sent_num != status_num) {
                // The state changed while this status was on the bus: its ack
                // would not count, so send the new one without waiting.
            } else if (st == kTxDone) {
                wait_ack = 1;
                ack_gaps = (uint8_t)(port->stream_ends() - (port->idle_ticks() >= ms(30)));
            } else {
                fail_attempt();
            }
        }
        slot_kind = kKindNone;
        mac.tx_release(s);
    } else if (st == kTxFree) {
        slot_kind = kKindNone; // withdrawn
    }

    // Received frames; stop at the first one the application must see.
    DeviceEvent    ev = kDevNone;
    const RxFrame* f;
    while (ev == kDevNone && (f = mac.rx_peek()) != 0) {
        if (rx_device(f->data, f->len, addr, m) == kOk) ev = handle(m, now);
        if (ev == kDevCommand)
            hold_rx = 1; // m.data points into the frame until the next poll
        else
            mac.rx_release();
    }

    // No ack within 30 ms of idle bus after our status (counted by the PHY, so
    // a late poll cannot miss it).
    if (wait_ack && port->stream_ends() != ack_gaps) {
        wait_ack = 0;
        fail_attempt();
    }

    // DATA line warnings, sticky for 60 s after the condition is gone.
    uint8_t code = 0;
    if (mac.short_count != seen_short) {
        seen_short = mac.short_count;
        code       = 0x06;
    }
    if (mac.stuck_count != seen_stuck) {
        seen_stuck = mac.stuck_count;
        code       = 0x08;
    }
    uint8_t line = mac.line;
    if (line == kLineShorted) code = 0x06;
    if (line == kLineStuckLow) code = 0x08;
    if (code) {
        if (warning != code) {
            warning         = code;
            warning_changed = 1;
        }
        warning_until = now + kStickyMs;
    } else if (warning && due(now, warning_until)) {
        warning         = 0;
        warning_changed = 1;
    }
    if (ev == kDevNone && warning_changed) {
        warning_changed = 0;
        ev              = kDevLineWarning;
    }

    // Sending. A reply waits until the application has applied the command.
    if (ev != kDevCommand) {
        if (s->state == kTxFree)
            build_next(now);
        else if (s->state == kTxReady && reply != kReplyNone && slot_kind != kKindReply)
            mac.tx_cancel(s); // a reply goes first; the withdrawn frame is rebuilt later
    }

    // Enter update mode once no reply is due or on the bus any more.
    if (ev == kDevNone && update && reply == kReplyNone && slot_kind != kKindReply) {
        update = 0;
        ev     = kDevEnterUpdate;
    }
    return ev;
}

bool Device::send(uint8_t type, const uint8_t* data, uint8_t len) {
    TxSlot* s = &port->mac.tx[0];
    if (addr < 0 || s->state != kTxFree || reply != kReplyNone) return false;
    uint8_t n = build(s->data, (uint8_t)(kAddrBackward | addr), (uint8_t)(type & ~kTypeR), data, len);
    if (!n) return false;
    port->mac.tx_commit(s, n, kAccessUnsolicited, 0);
    slot_kind = kKindOther;
    return true;
}

} // namespace ddbus

#include "ddbus/host.h"

namespace ddbus {

using namespace link;
using namespace hostlink;

namespace hostlink {

uint16_t cobs_encode(const uint8_t* in, uint16_t n, uint8_t* out) {
    uint16_t code_at = 0, o = 1;
    uint8_t  code    = 1;
    for (uint16_t i = 0; i < n; i++) {
        if (in[i] == 0) {
            out[code_at] = code;
            code_at      = o++;
            code         = 1;
        } else {
            out[o++] = in[i];
            if (++code == 0xFF) {
                out[code_at] = code;
                code_at      = o++;
                code         = 1;
            }
        }
    }
    out[code_at] = code;
    return o;
}

int cobs_decode(const uint8_t* in, uint16_t n, uint8_t* out, uint16_t max) {
    uint16_t i = 0, o = 0;
    while (i < n) {
        uint8_t code = in[i++];
        if (code == 0) return -1;
        for (uint8_t k = 1; k < code; k++) {
            if (i >= n || o >= max || in[i] == 0) return -1;
            out[o++] = in[i++];
        }
        if (code != 0xFF && i < n) {
            if (o >= max) return -1;
            out[o++] = 0;
        }
    }
    return o;
}

uint16_t frame(const uint8_t* msg, uint16_t n, uint8_t* out) {
    uint8_t raw[kMsgMax + 2];
    for (uint16_t i = 0; i < n; i++) raw[i] = msg[i];
    put_u16(raw + n, crc16(msg, (uint8_t)n));
    uint16_t e = cobs_encode(raw, (uint16_t)(n + 2), out);
    out[e]     = 0;
    return (uint16_t)(e + 1);
}

} // namespace hostlink

void Host::init(ControllerLine** lines_, uint8_t n, const HostIdentity* id) {
    lines = n > kHostMaxLines ? kHostMaxLines : n;
    for (uint8_t i = 0; i < lines; i++) {
        line[i]           = lines_[i];
        line[i]->sink.fn  = &Host::sink;
        line[i]->sink.ctx = this;
        line[i]->sink.line = i;
    }
    ident = id;
    for (uint8_t i = 0; i < kHostMaxBatches; i++) batch[i].used = 0;
    rx_n = rx_skip = 0;
    tx_r = tx_w = 0;
    list_active = 0;
    bres_lines = bnext_used = 0;
    stats.rx_messages = stats.rx_bad_crc = stats.rx_bad = stats.tx_dropped = stats.tx_stalls = 0;
}

uint16_t Host::tx_used() const {
    return (uint16_t)((tx_w + DDBUS_HOST_TX_SIZE - tx_r) % DDBUS_HOST_TX_SIZE);
}

// Queues one message, whole or not at all.
bool Host::send(const uint8_t* m, uint8_t n) {
    uint8_t  f[kMsgMax + 2 + 4];
    uint16_t len  = frame(m, n, f);
    uint16_t free = (uint16_t)(DDBUS_HOST_TX_SIZE - 1 - tx_used());
    if (len > free) {
        stats.tx_dropped++;
        return false;
    }
    for (uint16_t i = 0; i < len; i++) {
        tx[tx_w] = f[i];
        tx_w     = (uint16_t)((tx_w + 1) % DDBUS_HOST_TX_SIZE);
    }
    return true;
}

uint16_t Host::tx_take(uint8_t* out, uint16_t max) {
    uint16_t n = 0;
    while (n < max && tx_r != tx_w) {
        out[n++] = tx[tx_r];
        tx_r     = (uint16_t)((tx_r + 1) % DDBUS_HOST_TX_SIZE);
    }
    return n;
}

void Host::rx_bytes(const uint8_t* d, uint16_t n) {
    for (uint16_t i = 0; i < n; i++) {
        uint8_t b = d[i];
        if (b != 0) {
            if (rx_skip) continue;
            if (rx_n == sizeof rx_buf) {
                rx_skip = 1; // too long: wait for the next frame
                rx_n    = 0;
                stats.rx_bad++;
                continue;
            }
            rx_buf[rx_n++] = b;
            continue;
        }
        // 0x00 ends a frame
        if (!rx_skip && rx_n) {
            uint8_t m[kMsgMax + 2];
            int     len = cobs_decode(rx_buf, rx_n, m, sizeof m);
            if (len < 3) {
                stats.rx_bad++;
            } else if (crc16(m, (uint8_t)(len - 2)) != get_u16(m + len - 2)) {
                stats.rx_bad_crc++;
            } else {
                stats.rx_messages++;
                handle(m, (uint8_t)(len - 2));
            }
        }
        rx_n    = 0;
        rx_skip = 0;
    }
}

void Host::result(uint16_t batch_id, uint8_t index, uint8_t res) {
    uint8_t m[5] = {kResult, (uint8_t)batch_id, (uint8_t)(batch_id >> 8), index, res};
    send(m, 5);
}

void Host::batch_done(uint8_t slot) {
    uint8_t m[3] = {kBatchDone, (uint8_t)batch[slot].id, (uint8_t)(batch[slot].id >> 8)};
    send(m, 3);
    batch[slot].used = 0;
}

void Host::handle(const uint8_t* m, uint8_t n) {
    uint8_t type = m[0];
    if (type == kBatchMessage) {
        // id (2), index (1), flags (1), device ID (8), message type (1), data
        if (n < 14 || n - 14 > kMaxData) {
            stats.rx_bad++;
            return;
        }
        uint16_t       id    = get_u16(m + 1);
        uint8_t        index = m[3];
        uint8_t        flags = m[4];
        const uint8_t* dev   = m + 5;
        uint8_t        mtype = m[13];

        int8_t slot = -1;
        for (uint8_t i = 0; i < kHostMaxBatches; i++)
            if (batch[i].used && !batch[i].closed && batch[i].id == id) slot = (int8_t)i;
        if (slot < 0)
            for (uint8_t i = 0; i < kHostMaxBatches; i++)
                if (!batch[i].used) {
                    slot             = (int8_t)i;
                    batch[i].used    = 1;
                    batch[i].closed  = 0;
                    batch[i].id      = id;
                    batch[i].outstanding = 0;
                    break;
                }
        if (slot < 0) { // no room for another batch
            result(id, index, kResBusy);
            if (flags & kBatchLast) {
                uint8_t d[3] = {kBatchDone, (uint8_t)id, (uint8_t)(id >> 8)};
                send(d, 3);
            }
            return;
        }

        int8_t ln = -1;
        for (uint8_t i = 0; i < lines; i++)
            if (line[i]->find(dev) >= 0) ln = (int8_t)i;
        if (ln < 0) {
            result(id, index, kResUnknownDevice);
        } else {
            uint16_t tag = (uint16_t)((slot << 8) | index);
            if (line[ln]->submit(dev, mtype, m + 14, (uint8_t)(n - 14), tag, true) == kSubmitOk)
                batch[slot].outstanding++;
            else
                result(id, index, kResBusy);
        }

        if (flags & kBatchLast) {
            batch[slot].closed = 1;
            for (uint8_t i = 0; i < lines; i++) line[i]->release(0xFF00, (uint16_t)(slot << 8));
            if (!batch[slot].outstanding) batch_done((uint8_t)slot);
        }
    } else if (type == kBroadcast) {
        if (n < 2 || n - 2 > kMaxData) {
            stats.rx_bad++;
            return;
        }
        for (uint8_t i = 0; i < lines; i++) line[i]->broadcast(m[1], m + 2, (uint8_t)(n - 2));
#if DDBUS_LEGACY
    } else if (type == kLegacyFrame) {
        // id (2), line (1), frame. Answered like a one-message batch: result, batch done.
        if (n < 4) {
            stats.rx_bad++;
            return;
        }
        uint16_t id = get_u16(m + 1);
        uint8_t  ln = m[3];
        if (ln < lines && line[ln]->legacy(m + 4, (uint8_t)(n - 4), id)) return; // kCtrlLegacyDone follows
        uint8_t r[5] = {kResult, (uint8_t)id, (uint8_t)(id >> 8), 0, kResUnknownDevice}; // bad line or frame
        send(r, 5);
        uint8_t d[3] = {kBatchDone, (uint8_t)id, (uint8_t)(id >> 8)};
        send(d, 3);
#endif
    } else if (type == kBroadcastResult) {
        // id (2), message type (1), data: answered with "sent" once out on every
        // line; one more may wait behind it, beyond that "busy".
        if (n < 4 || n - 4 > kMaxData) {
            stats.rx_bad++;
            return;
        }
        uint16_t id = get_u16(m + 1);
        uint8_t  len = (uint8_t)(n - 4);
        if (!bres_lines && !bnext_used && bcast_start(id, m[3], m + 4, len)) return;
        if (!bnext_used) {
            bnext_used = 1;
            bnext_id   = id;
            bnext_type = m[3];
            bnext_len  = len;
            copy(bnext_data, m + 4, len);
            return;
        }
        bcast_answer(id, kResBusy);
    } else if (type == kGetDeviceList) {
        list_active = 1;
        list_line   = 0;
        list_addr   = 0;
    } else if (type == kRescan) {
        for (uint8_t i = 0; i < lines; i++) line[i]->rescan();
    } else if (type == kGetInfo) {
        uint8_t r[20];
        r[0] = kControllerInfo;
        r[1] = kProtocolVersion;
        copy(r + 2, ident->vendor_id, 8);
        put_u16(r + 10, ident->product_id);
        r[12] = ident->hw_version;
        put_u16(r + 13, ident->fw_version);
        r[15] = lines;
        put_u16(r + 16, stats.tx_dropped); // diagnostics since start (Appendix A)
        put_u16(r + 18, stats.tx_stalls);
        send(r, 20);
    } else {
        stats.rx_bad++;
    }
}

// One device-list entry per call while there is room in the TX buffer.
// Starts a broadcast with result on every line; false if a line is still busy with one.
bool Host::bcast_start(uint16_t id, uint8_t type, const uint8_t* data, uint8_t len) {
    for (uint8_t i = 0; i < lines; i++)
        if (line[i]->bcast_state != 0) return false;
    for (uint8_t i = 0; i < lines; i++) line[i]->broadcast(type, data, len, true, id);
    bres_lines = lines;
    bres_id    = id;
    return true;
}

void Host::bcast_answer(uint16_t id, uint8_t res) {
    uint8_t r[5] = {kResult, (uint8_t)id, (uint8_t)(id >> 8), 0, res};
    send(r, 5);
    uint8_t d[3] = {kBatchDone, (uint8_t)id, (uint8_t)(id >> 8)};
    send(d, 3);
}

void Host::device_list_step() {
    while (list_active) {
        if (list_line >= lines) {
            uint8_t d = kDeviceListDone;
            if (send(&d, 1)) list_active = 0;
            return;
        }
        const CtrlDevice& dv = line[list_line]->dev[list_addr];
        if (dv.used && dv.confirmed) {
            if (DDBUS_HOST_TX_SIZE - 1 - tx_used() < 2 * (kMsgMax + 4)) return; // later
            uint8_t m[10 + kCtrlAdvertMax];
            m[0] = kDeviceAppeared;
            copy(m + 1, dv.id, 8);
            m[9] = list_line;
            copy(m + 10, dv.advert, dv.advert_len);
            send(m, (uint8_t)(10 + dv.advert_len));
        }
        if (++list_addr == kMaxDevices) {
            list_addr = 0;
            list_line++;
        }
    }
}

void Host::sink(void* ctx, uint8_t ln, const CtrlEvent& e) { static_cast<Host*>(ctx)->event(ln, e); }

void Host::event(uint8_t ln, const CtrlEvent& e) {
    uint8_t m[kMsgMax];
    if (e.type == kCtrlResult) {
        uint8_t slot = (uint8_t)(e.tag >> 8), index = (uint8_t)e.tag;
        if (slot >= kHostMaxBatches || !batch[slot].used) return;
        HostBatch& b = batch[slot];
        m[0] = kResult;
        put_u16(m + 1, b.id);
        m[3]      = index;
        m[4]      = e.result;
        uint8_t n = 5;
        if (e.result == kResReply) {
            m[5] = e.msg_type;
            copy(m + 6, e.data, e.len);
            n = (uint8_t)(6 + e.len);
        }
        send(m, n);
        if (b.outstanding) b.outstanding--;
        if (b.closed && !b.outstanding) batch_done(slot);
#if DDBUS_LEGACY
    } else if (e.type == kCtrlLegacyDone) {
        uint8_t r[5] = {kResult, (uint8_t)e.tag, (uint8_t)(e.tag >> 8), 0, e.result};
        send(r, 5);
        uint8_t d[3] = {kBatchDone, (uint8_t)e.tag, (uint8_t)(e.tag >> 8)};
        send(d, 3);
#endif
    } else if (e.type == kCtrlBroadcastDone) {
        if (bres_lines && e.tag == bres_id && --bres_lines == 0) {
            bcast_answer(bres_id, kResSent);
            if (bnext_used && bcast_start(bnext_id, bnext_type, bnext_data, bnext_len)) bnext_used = 0;
        }
    } else if (e.type == kCtrlDeviceMessage) {
        m[0] = kDeviceMessage;
        copy(m + 1, e.device_id, 8);
        m[9] = e.msg_type;
        copy(m + 10, e.data, e.len);
        send(m, (uint8_t)(10 + e.len));
    } else if (e.type == kCtrlDeviceAppeared) {
        m[0] = kDeviceAppeared;
        copy(m + 1, e.device_id, 8);
        m[9]      = ln;
        uint8_t n = e.len > kCtrlAdvertMax ? kCtrlAdvertMax : e.len;
        copy(m + 10, e.data, n);
        send(m, (uint8_t)(10 + n));
    } else if (e.type == kCtrlDeviceRestarted || e.type == kCtrlDeviceMissing) {
        m[0] = e.type == kCtrlDeviceRestarted ? kDeviceRestarted : kDeviceMissing;
        copy(m + 1, e.device_id, 8);
        send(m, 9);
    } else if (e.type == kCtrlLineProblem || e.type == kCtrlLineFull) {
        m[0] = kLineProblem;
        m[1] = ln;
        m[2] = e.type == kCtrlLineFull ? 3 : e.detail; // kLineOk 0, kLineShorted 1, kLineStuckLow 2
        send(m, 3);
    }
}

void Host::poll(uint32_t now_ms) {
    CtrlEvent e;
    for (uint8_t i = 0; i < lines; i++) line[i]->poll(now_ms, e); // events arrive through the sink
    if (bnext_used && !bres_lines && bcast_start(bnext_id, bnext_type, bnext_data, bnext_len)) bnext_used = 0;
    device_list_step();
}

} // namespace ddbus

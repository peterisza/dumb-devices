#include "sim.h"
#include "ddbus/host.h"

#include <stdio.h>
#include <string.h>

using namespace ddbus;

namespace sim {

namespace {

// ------------------------------------------------------------------ random
struct Rng {
    uint64_t s;
    uint64_t next() { // splitmix64
        uint64_t z = (s += 0x9E3779B97F4A7C15ull);
        z          = (z ^ (z >> 30)) * 0xBF58476D1CE4E5B9ull;
        z          = (z ^ (z >> 27)) * 0x94D049BB133111EBull;
        return z ^ (z >> 31);
    }
    double uniform() { return (double)(next() >> 11) * (1.0 / 9007199254740992.0); }
    // exponential with the given mean
    double expo(double mean) {
        double u = uniform();
        if (u < 1e-300) u = 1e-300;
        double l = 0, x = 1 - u; // -ln(1-u) without libm
        // ln via series on mantissa is overkill: use repeated sqrt-free approximation
        // ln(x) = 2*atanh((x-1)/(x+1)), good for x in (0,1]
        double y = (x - 1) / (x + 1), y2 = y * y, term = y;
        for (int k = 1; k < 200; k += 2) {
            l += term / k;
            term *= y2;
            if (term > -1e-17 && term < 1e-17) break;
        }
        return -2 * l * mean;
    }
};

// ------------------------------------------------------------------ events
enum EvType : uint8_t { kEvTick, kEvUartEdge, kEvUartDone, kEvPoll, kEvFault, kEvGlitch };

struct Event {
    int64_t  t;
    uint32_t seq;
    uint8_t  type;
    uint8_t  node; // node index, or fault code / glitch target
};

constexpr int kHeapSize = 1 << 16;

struct Heap {
    Event    e[kHeapSize];
    int      n;
    uint32_t seq;
    static bool less(const Event& a, const Event& b) { return a.t < b.t || (a.t == b.t && a.seq < b.seq); }
    bool push(int64_t t, uint8_t type, uint8_t node) {
        if (n == kHeapSize) return false;
        int i = n++;
        e[i]  = Event{t, seq++, type, node};
        while (i > 0) {
            int p = (i - 1) / 2;
            if (!less(e[i], e[p])) break;
            Event x = e[i]; e[i] = e[p]; e[p] = x;
            i = p;
        }
        return true;
    }
    Event pop() {
        Event top = e[0];
        e[0]      = e[--n];
        int i     = 0;
        for (;;) {
            int l = 2 * i + 1, r = l + 1, m = i;
            if (l < n && less(e[l], e[m])) m = l;
            if (r < n && less(e[r], e[m])) m = r;
            if (m == i) break;
            Event x = e[i]; e[i] = e[m]; e[m] = x;
            i = m;
        }
        return top;
    }
};

// ------------------------------------------------------------------ line
constexpr int kHist = 1 << 15;
struct Transition {
    int64_t t;
    uint8_t low;
};

constexpr int kFlips = 64;
struct Flips {
    int64_t from[kFlips], to[kFlips];
    int     n; // total ever added (ring)
    void add(int64_t a, int64_t b) {
        from[n % kFlips] = a;
        to[n % kFlips]   = b;
        n++;
    }
    bool active(int64_t t) const {
        for (int k = 0; k < n && k < kFlips; k++) {
            int i = (n - 1 - k) % kFlips;
            if (to[i] < t - 5000000) break; // older ones cannot matter
            if (from[i] <= t && t < to[i]) return true;
        }
        return false;
    }
};

// ------------------------------------------------------------------ nodes
struct Node {
    bool     controller;
    int64_t  boot;     // powered up at
    double   period;   // tick period, ns
    double   bit;      // UART bit time, ns
    double   err;      // relative clock error
    double   next_tick_f;
    bool     ticking;
    bool     driving;
    int64_t  drive_since;
    // UART
    bool     uart_busy;
    int64_t  uart_start;
    int      rx_reg;
    bool     rx_err;
    long     uart_overruns;
    Flips    flips;
    // bus objects
    RxFrame  rx[4];
    TxSlot   tx[4];
    Port     port;
    // device
    Device   dev;
    Identity id;
    uint8_t  status[5]; // error code, current (2), temperature, press counter
    int      presses_done;
    int64_t  next_press;
    bool     started; // traffic started
    int64_t  press_t[kMaxMessages];
    uint8_t  cmd_seen[kMaxMessages];
};

struct HostDev {
    int     counted;     // presses the host has counted
    int     last_counter;
    bool    baseline;
    int     next_msg;    // next message number to submit
    int     acked;       // messages with a reply
    uint8_t acked_map[kMaxMessages];
    uint8_t queued_map[kMaxMessages];
    int     resubmit_q[kMaxMessages];
    int     resubmit_n;
    bool    outstanding; // a message to it is in an open batch
    int64_t sent_ns[kMaxMessages]; // when the host first submitted each message (0 = not yet)
};

struct SimBatch {
    uint16_t id;
    bool     open;
    int      n;
    int      dev[kSimMaxDevices];
    int      seq[kSimMaxDevices];
    bool     result[kSimMaxDevices]; // its result arrived
};

struct World {
    Params         p;
    Rng            rng;
    Heap           heap;
    Transition     hist[kHist];
    long           hist_n;
    uint64_t       drivers; // bit per node driving low
    bool           forced_high, forced_low;
    Flips          gflips;
    Node           node[kSimMaxNodes];
    int            n;
    ControllerLine ctrl;
    Host           hostl;       // the controller's host link, driven with bytes like over USB
    HostIdentity   hid;
    SimBatch       batches[8];
    int            open_batches;
    uint16_t       next_batch_id;
    HostDev        host[kSimMaxNodes];
    Result         r;
    int64_t        now;
    double         lat_sum;
    long           lat_n;
    double         cmd_lat_sum;
    long           cmd_lat_n;
    int64_t        next_legacy;
    uint16_t       legacy_id;
    bool           legacy_sending; // the controller is sending a legacy frame
    bool           legacy_after;   // waiting for the first edge after a legacy frame
    int64_t        legacy_last_rise;
};

World g; // host-only simulator state

inline bool hist_low_at(int64_t t, long* idx_out) {
    long i = g.hist_n - 1;
    long stop = g.hist_n > kHist ? g.hist_n - kHist : 0;
    while (i >= stop && g.hist[i % kHist].t > t) i--;
    if (idx_out) *idx_out = i;
    return i >= stop && g.hist[i % kHist].low;
}

// Line level as receiver `i` sees it at time t (true = high).
bool seen_high(int i, int64_t t) {
    int64_t x   = t - g.p.fall_delay_ns;
    long    idx = 0;
    bool    low = hist_low_at(x, &idx);
    if (low) {
        // it rose again before t - rise_delay?
        long nx = idx + 1;
        if (nx < g.hist_n && g.hist[nx % kHist].t <= t - g.p.rise_delay_ns) low = false;
    }
    bool high = !low;
    if (g.node[i].flips.n && g.node[i].flips.active(t)) high = !high;
    if (g.gflips.n && g.gflips.active(t)) high = !high;
    return high;
}

void update_line(int64_t t) {
    bool low  = !g.forced_high && (g.forced_low || g.drivers != 0);
    bool prev = g.hist_n ? g.hist[(g.hist_n - 1) % kHist].low : false;
    if (low == prev) return;
    g.hist[g.hist_n % kHist] = Transition{t, (uint8_t)low};
    g.hist_n++;
    if (low && g.legacy_after) { // silence after a legacy frame
        int64_t gap = t - g.legacy_last_rise;
        if (!g.r.legacy_min_gap_ns || gap < g.r.legacy_min_gap_ns) g.r.legacy_min_gap_ns = gap;
        g.legacy_after = false;
    }
    if (low)
        for (int i = 0; i < g.n; i++) g.heap.push(t + g.p.fall_delay_ns, kEvUartEdge, (uint8_t)i);
}

void set_drive(int i, bool low, int64_t t) {
    Node& nd = g.node[i];
    if (low == nd.driving) return;
    if (nd.driving && g.forced_high) { // conduction into a short ends
        int64_t d = t - nd.drive_since;
        if (d > g.r.max_conduction_ns) g.r.max_conduction_ns = d;
    }
    nd.driving = low;
    if (low) {
        nd.drive_since = t;
        g.drivers |= 1ull << i;
    } else {
        g.drivers &= ~(1ull << i);
    }
    update_line(t);
}

void start_ticks(int i, int64_t t) {
    Node& nd = g.node[i];
    if (nd.ticking) return;
    nd.ticking     = true;
    nd.next_tick_f = (double)t + nd.period;
    g.heap.push((int64_t)nd.next_tick_f, kEvTick, (uint8_t)i);
}

uint32_t local_ms(int i, int64_t t) { return (uint32_t)((double)t / (1.0 + g.node[i].err) / 1e6); }

// ------------------------------------------------------------------ UART
// 3-sample majority around the bit centre (samples 7, 8, 9 of 16).
bool sample_bit(int i, int64_t start, int k) {
    const Node& nd = g.node[i];
    int         ones = 0;
    for (int s = 7; s <= 9; s++)
        ones += seen_high(i, start + (int64_t)((k * 16 + s) * nd.bit / 16.0));
    return ones >= 2;
}

void uart_edge(int i, int64_t t) {
    Node& nd = g.node[i];
    if (nd.uart_busy || t < nd.boot) return; // not powered yet
    if (seen_high(i, t) || !seen_high(i, t - 1)) return; // not a falling edge
    nd.uart_busy  = true;
    nd.uart_start = t;
    g.heap.push(t + (int64_t)(9.5 * nd.bit) + 1, kEvUartDone, (uint8_t)i);
}

void uart_done(int i, int64_t t) {
    Node& nd     = g.node[i];
    nd.uart_busy = false;
    if (sample_bit(i, nd.uart_start, 0)) return; // false start (noise)
    uint8_t b = 0;
    for (int k = 1; k <= 8; k++)
        if (sample_bit(i, nd.uart_start, k)) b |= (uint8_t)(1 << (k - 1));
    bool fe = !sample_bit(i, nd.uart_start, 9);
    if (nd.rx_reg >= 0) {
        nd.uart_overruns++; // previous byte not read: this one is lost
    } else {
        nd.rx_reg = b;
        nd.rx_err = fe;
    }
    if (!nd.ticking) { // UART interrupt wakes the port
        nd.port.wake_from_rx();
        start_ticks(i, t);
    }
}

// ------------------------------------------------------------------ apps
void make_payload(int dev, int seq, uint8_t* d, uint8_t* len) {
    if (g.p.payload_mode == 1) { // same length for everyone: packed frames
        *len = 4;
        d[0] = (uint8_t)seq; d[1] = (uint8_t)(seq >> 8);
        d[2] = (uint8_t)(dev * 31 + seq); d[3] = (uint8_t)(dev * 7 + seq * 3);
        return;
    }
    if (g.p.payload_mode == 2) { // the same for every device: multicast frames
        *len = 4;
        d[0] = (uint8_t)seq; d[1] = (uint8_t)(seq >> 8);
        d[2] = (uint8_t)(seq * 5); d[3] = (uint8_t)(seq * 11);
        return;
    }
    uint32_t x = (uint32_t)(dev * 7919 + seq * 104729 + 17);
    *len       = (uint8_t)(3 + (x % 12));
    d[0]       = (uint8_t)seq;
    d[1]       = (uint8_t)(seq >> 8);
    for (uint8_t k = 2; k < *len; k++) {
        x    = x * 1103515245u + 12345u;
        d[k] = (uint8_t)(x >> 16);
    }
}

bool all_assigned() {
    for (int i = 1; i < g.n; i++)
        if (g.ctrl.find(g.node[i].id.device_id) < 0 || !g.ctrl.dev[g.ctrl.find(g.node[i].id.device_id)].confirmed)
            return false;
    return true;
}

int node_by_id(const uint8_t* id) {
    for (int i = 1; i < g.n; i++)
        if (memcmp(g.node[i].id.device_id, id, 8) == 0) return i;
    return -1;
}

void device_poll(int i, int64_t t) {
    Node&         nd = g.node[i];
    link::Message m;
    uint32_t      ms_now = local_ms(i, t);

    // button presses
    if (nd.started && nd.presses_done < g.p.presses && t >= nd.next_press) {
        nd.press_t[nd.presses_done++] = t;
        nd.status[4]++;
        nd.dev.state_changed();
        nd.next_press = t + (int64_t)g.rng.expo((double)g.p.press_spacing_ns) + 1;
    }

    for (int k = 0; k < 4; k++) {
        DeviceEvent e = nd.dev.poll(ms_now, m);
        if (e == kDevNone) break;
        if (e == kDevCommand) {
            uint8_t want[link::kMaxData], len;
            int     seq = m.len >= 2 ? (m.data[0] | (m.data[1] << 8)) : -1;
            if (seq < 0 || seq >= kMaxMessages) {
                g.r.bad_payloads++;
                continue;
            }
            make_payload(i, seq, want, &len);
            if (m.len != len || memcmp(m.data, want, len) != 0)
                g.r.bad_payloads++;
            else {
                if (!nd.cmd_seen[seq] && g.host[i].sent_ns[seq]) { // command delay: host -> device
                    int64_t lat = t - g.host[i].sent_ns[seq];
                    if (lat > g.r.max_cmd_latency_ns) g.r.max_cmd_latency_ns = lat;
                    g.cmd_lat_sum += (double)lat;
                    g.cmd_lat_n++;
                }
                nd.cmd_seen[seq] = 1;
            }
        } else if (e == kDevLineWarning) {
            nd.status[0] = nd.dev.warning;
            nd.dev.state_changed();
        }
    }
}

void status_counters(int i, const uint8_t* data, uint8_t len, int64_t t) {
    if (i <= 0 || len < 6) return;
    HostDev& h   = g.host[i];
    int      ctr = data[5];
    if (!h.baseline) { // first status: starting point (the sim starts presses after assignment)
        h.baseline     = true;
        h.last_counter = ctr;
        h.counted += ctr; // presses never happen before the first status here
        return;
    }
    int delta      = (ctr - h.last_counter) & 0xFF;
    h.last_counter = ctr;
    for (int k = 0; k < delta; k++) {
        int idx = h.counted + k;
        if (idx < g.node[i].presses_done) {
            int64_t lat = t - g.node[i].press_t[idx];
            if (lat > g.r.max_press_latency_ns) g.r.max_press_latency_ns = lat;
            g.lat_sum += (double)lat;
            g.lat_n++;
        }
    }
    h.counted += delta;
}

// One message from the controller's host link.
void host_message(const uint8_t* m, int n, int64_t t) {
    using namespace hostlink;
    uint8_t type = m[0];
    if ((type == kResult || type == kBatchDone) && n >= 3 && link::get_u16(m + 1) >= 0xF000) { // legacy
        if (type == kResult) {
            if (n >= 5 && m[4] == kResSent) g.r.legacy_out++;
            else if (n >= 5 && m[4] == kResBusy) g.r.busy++;
            else g.r.host_errors++;
        }
        return;
    }
    if (type == kResult && n >= 5) {
        uint16_t id = link::get_u16(m + 1);
        uint8_t  index = m[3], res = m[4];
        SimBatch* b = 0;
        for (auto& x : g.batches)
            if (x.open && x.id == id) b = &x;
        if (!b || index >= b->n || b->result[index]) { // unknown, or a second result
            g.r.host_errors++;
            return;
        }
        b->result[index] = true;
        int      i   = b->dev[index];
        int      seq = b->seq[index];
        HostDev& h   = g.host[i];
        h.outstanding = false;
        if (res == kResReply) {
            if (n < 6 || (m[5] & ~link::kTypeR) != link::kStatus) g.r.host_errors++;
            if (!h.acked_map[seq]) {
                h.acked_map[seq] = 1;
                h.acked++;
            }
            status_counters(i, m + 6, (uint8_t)(n - 6), t);
        } else if (res == kResNoReply || res == kResBusy || res == kResUnknownDevice) {
            if (res == kResNoReply) g.r.no_reply++;
            if (res == kResBusy) g.r.busy++;
            if (res == kResUnknownDevice) g.r.host_errors++;
            if (g.p.resubmit) h.resubmit_q[h.resubmit_n++] = seq;
        } else {
            g.r.host_errors++;
        }
    } else if (type == kBatchDone && n >= 3) {
        uint16_t id = link::get_u16(m + 1);
        for (auto& x : g.batches)
            if (x.open && x.id == id) {
                x.open = false;
                g.open_batches--;
                for (int k = 0; k < x.n; k++)
                    if (!x.result[k]) g.r.host_errors++; // done before all results
                return;
            }
        g.r.host_errors++;
    } else if (type == kDeviceMessage && n >= 10) {
        int i = node_by_id(m + 1);
        if ((m[9] & ~link::kTypeR) == link::kStatus) status_counters(i, m + 10, (uint8_t)(n - 10), t);
    } else if (type == kDeviceAppeared && n >= 10) {
        int i = node_by_id(m + 1);
        if (g.p.verbose) printf("%10.3f ms  device %d appeared on line %d\n", t / 1e6, i, m[9]);
        if (i > 0) g.host[i].baseline = false;
    } else if (type == kDeviceRestarted && n >= 9) {
        g.r.restarts++;
        int i = node_by_id(m + 1);
        if (i > 0) {
            g.host[i].baseline     = true;
            g.host[i].last_counter = 0;
        }
    }
}

// The host sends a batch: the next message for every device that has none open.
void host_submit() {
    int max_open = g.p.payload_mode == 2 ? 1 : 2;
    if (g.open_batches >= max_open) return;
    SimBatch* b = 0;
    for (auto& x : g.batches)
        if (!x.open) b = &x;
    if (!b) return;
    b->n = 0;
    for (int i = 1; i < g.n; i++) {
        Node&    nd = g.node[i];
        HostDev& h  = g.host[i];
        if (!nd.started || h.outstanding) continue;
        int seq = -1;
        if (h.resubmit_n) {
            seq = h.resubmit_q[0];
            for (int k = 1; k < h.resubmit_n; k++) h.resubmit_q[k - 1] = h.resubmit_q[k];
            h.resubmit_n--;
        } else if (h.next_msg < g.p.messages) {
            seq = h.next_msg++;
        }
        if (seq < 0) continue;
        h.outstanding  = true;
        if (!h.sent_ns[seq]) h.sent_ns[seq] = g.now;
        b->result[b->n] = false;
        b->dev[b->n]   = i;
        b->seq[b->n++] = seq;
    }
    if (!b->n) return;
    b->id   = g.next_batch_id++;
    b->open = true;
    g.open_batches++;
    for (int k = 0; k < b->n; k++) {
        uint8_t m[hostlink::kMsgMax], d[link::kMaxData], len;
        make_payload(b->dev[k], b->seq[k], d, &len);
        m[0] = hostlink::kBatchMessage;
        link::put_u16(m + 1, b->id);
        m[3] = (uint8_t)k;
        m[4] = k == b->n - 1 ? hostlink::kBatchLast : 0;
        memcpy(m + 5, g.node[b->dev[k]].id.device_id, 8);
        m[13] = 0x81 | link::kTypeR;
        memcpy(m + 14, d, len);
        uint8_t f[hostlink::kMsgMax + 8];
        uint16_t fl = hostlink::frame(m, (uint16_t)(14 + len), f);
        g.hostl.rx_bytes(f, fl);
    }
}

void controller_poll(int i, int64_t t) {
    static int last_scan = -1, last_q = -1;
    if (g.p.verbose && (g.ctrl.scan_count != last_scan || g.ctrl.assign_n != last_q)) {
        last_scan = g.ctrl.scan_count;
        last_q    = g.ctrl.assign_n;
        printf("%10.3f ms  scan %d queued %d known %d\n", t / 1e6, last_scan, last_q, g.ctrl.device_count());
    }
    g.hostl.poll(local_ms(i, t));
    // read what the controller sent to the host, as the USB host would
    static uint8_t out[DDBUS_HOST_TX_SIZE];
    uint16_t       n = g.hostl.tx_take(out, sizeof out);
    uint16_t       start = 0;
    for (uint16_t k = 0; k < n; k++) {
        if (out[k] != 0) continue;
        uint8_t raw[hostlink::kMsgMax + 4];
        int     len = hostlink::cobs_decode(out + start, (uint16_t)(k - start), raw, sizeof raw);
        start       = (uint16_t)(k + 1);
        if (len < 3 || link::crc16(raw, (uint8_t)(len - 2)) != link::get_u16(raw + len - 2)) {
            g.r.host_errors++;
            continue;
        }
        host_message(raw, len - 2, t);
    }
    if (start != n) g.r.host_errors++; // a frame split across reads cannot happen here
    if (g.r.assigned_ns && t >= g.r.assigned_ns + g.p.host_start_ns) host_submit();
    if (g.p.legacy_every_ns && g.r.assigned_ns && t >= g.next_legacy) {
        g.next_legacy = t + g.p.legacy_every_ns;
        // 3 lights: count - 1, 2 bytes each, fade (big-endian), brightness, CRC-8/ATM
        uint8_t m[4 + 11];
        m[0] = 0x06;
        link::put_u16(m + 1, (uint16_t)(0xF000 | (g.legacy_id++ & 0x0FFF)));
        m[3]     = 0;
        uint8_t* f = m + 4;
        f[0] = 2;
        for (int k = 1; k <= 6; k++) f[k] = (uint8_t)(g.rng.next() >> 24);
        f[7] = 0x01; f[8] = 0xF4; f[9] = 0xFF;
        uint8_t crc = 0;
        for (int k = 0; k < 10; k++) {
            crc ^= f[k];
            for (int b = 0; b < 8; b++) crc = (uint8_t)(crc & 0x80 ? (crc << 1) ^ 0x07 : crc << 1);
        }
        f[10] = crc;
        uint8_t fr[hostlink::kMsgMax + 8];
        uint16_t fl = hostlink::frame(m, sizeof m, fr);
        g.hostl.rx_bytes(fr, fl);
        g.r.legacy_sent++;
    }
}

bool traffic_done() {
    for (int i = 1; i < g.n; i++) {
        const Node&    nd = g.node[i];
        const HostDev& h  = g.host[i];
        if (nd.presses_done < g.p.presses || h.counted < g.p.presses) return false;
        if (h.acked < g.p.messages) return false;
        for (int s = 0; s < g.p.messages; s++)
            if (!nd.cmd_seen[s]) return false;
    }
    return true;
}

void setup(const Params& p) {
    memset(&g, 0, sizeof(g));
    g.p     = p;
    g.rng.s = p.seed * 0x2545F4914F6CDD1Dull + 1;
    g.n     = p.devices + 1;
    for (int i = 0; i < g.n; i++) {
        Node& nd       = g.node[i];
        nd.controller  = i == 0;
        nd.err         = (g.rng.uniform() * 2 - 1) * (i == 0 ? p.ctrl_clock : p.clock_spread);
        nd.period      = 1e9 / kTickHz * (1 + nd.err);
        nd.bit         = 1e9 / kBaud * (1 + nd.err);
        nd.rx_reg      = -1;
        for (int k = 0; k < 8; k++) nd.id.device_id[k] = (uint8_t)(g.rng.next() >> 24);
        for (int k = 0; k < 8; k++) nd.id.vendor_id[k] = (uint8_t)(0x40 + k);
        nd.id.product_id = 0x0102;
        nd.id.hw_version = 1;
        nd.id.fw_version = 1;
        nd.id.name       = "Sim device";
        nd.id.name_len   = 10;
        PortConfig c     = {p.timing, seed_from_id(nd.id.device_id), nd.rx, (uint8_t)(nd.controller ? 4 : 2),
                            nd.tx, (uint8_t)(nd.controller ? 4 : 1)};
        nd.port.init(c);
        int64_t boot = (int64_t)(g.rng.uniform() * 200e6); // devices power up within 200 ms
        if (nd.controller) {
            g.ctrl.init(&nd.port, 0);
            ControllerLine* ls[1] = {&g.ctrl};
            g.hostl.init(ls, 1, &g.hid);
            boot = 0;
        } else {
            nd.status[1] = 0x20;
            nd.status[3] = 25;
            nd.dev.init(&nd.port, &nd.id, nd.status, 5, local_ms(i, boot));
        }
        nd.boot = boot;
        g.heap.push(boot + (int64_t)(g.rng.uniform() * p.main_loop_ns), kEvPoll, (uint8_t)i);
        start_ticks(i, boot);
    }
    if (p.short_to > p.short_from) {
        g.heap.push(p.short_from, kEvFault, 1);
        g.heap.push(p.short_to, kEvFault, 2);
    }
    if (p.stuck_to > p.stuck_from) {
        g.heap.push(p.stuck_from, kEvFault, 3);
        g.heap.push(p.stuck_to, kEvFault, 4);
    }
    // noise: per bit time, probability ber of a flipped bit centre ~ rate * width / bit
    double bit = 1e9 / kBaud;
    if (p.ber_global > 0) g.heap.push((int64_t)g.rng.expo(bit * bit / (p.ber_global * p.glitch_ns)), kEvGlitch, 255);
    if (p.ber_local > 0)
        for (int i = 0; i < g.n; i++)
            g.heap.push((int64_t)g.rng.expo(bit * bit / (p.ber_local * p.glitch_ns)), kEvGlitch, (uint8_t)i);
}

} // namespace

Result run(const Params& p) {
    setup(p);
    double bit = 1e9 / kBaud;
    while (g.heap.n) {
        Event ev = g.heap.pop();
        int64_t t = ev.t;
        g.now     = t;
        if (t > p.limit_ns) {
            snprintf(g.r.why, sizeof g.r.why, "time limit reached (%s)",
                     g.r.assigned_ns ? "traffic not done" : "devices not all assigned");
            break;
        }
        g.r.events++;
        int i = ev.node;
        if (ev.type == kEvTick) {
            Node& nd = g.node[i];
            if (!nd.ticking) continue;
            bool line = seen_high(i, t);
            int  rx   = nd.rx_reg;
            bool fe   = nd.rx_err;
            nd.rx_reg = -1;
            bool low  = nd.port.tick(line, rx, fe);
            int64_t jitter = p.isr_jitter_ns ? (int64_t)(g.rng.uniform() * p.isr_jitter_ns) : 0;
            set_drive(i, low, t); // the output follows the line sample in the same ISR
            if (i == 0 && p.legacy_every_ns) {
                const Mac& m   = nd.port.mac;
                bool       leg = m.cur >= 0 && m.tx[m.cur].state == kTxSending && m.tx[m.cur].access == kAccessLegacy;
                if (leg && !g.legacy_sending) { // silence before it: from the last rise to its start bit
                    long    idx = 0;
                    hist_low_at(t - 1, &idx); // before its own start bit
                    int64_t last = idx >= 0 ? g.hist[idx % kHist].t : 0;
                    int64_t gap  = t - last;
                    if (!g.r.legacy_min_gap_ns || gap < g.r.legacy_min_gap_ns) g.r.legacy_min_gap_ns = gap;
                    g.r.legacy_on_bus++;
                }
                if (!leg && g.legacy_sending) {
                    long idx = 0;
                    hist_low_at(t, &idx);
                    g.legacy_last_rise = idx >= 0 ? g.hist[idx % kHist].t : t;
                    g.legacy_after     = true;
                }
                g.legacy_sending = leg;
            }
            if (!nd.port.needs_ticks() && !nd.driving) {
                nd.ticking = false;
            } else {
                nd.next_tick_f += nd.period;
                g.heap.push((int64_t)nd.next_tick_f + jitter, kEvTick, (uint8_t)i);
            }
        } else if (ev.type == kEvUartEdge) {
            uart_edge(i, t);
        } else if (ev.type == kEvUartDone) {
            uart_done(i, t);
        } else if (ev.type == kEvPoll) {
            if (g.node[i].controller)
                controller_poll(i, t);
            else
                device_poll(i, t);
            if (g.node[i].port.mac.busy()) start_ticks(i, t); // tx_commit restarts the timer
            g.heap.push(t + p.main_loop_ns, kEvPoll, (uint8_t)i);
            if (i == 0 && !g.r.assigned_ns && all_assigned()) {
                g.r.assigned_ns = t;
                for (int k = 1; k < g.n; k++) {
                    g.node[k].started    = true;
                    g.node[k].next_press = t + (int64_t)g.rng.expo((double)p.press_spacing_ns);
                }
            }
            if (i == 0 && g.r.assigned_ns && traffic_done()) {
                g.r.done_ns = t;
                g.r.ok      = true;
                break;
            }
        } else if (ev.type == kEvFault) {
            if (i == 1) g.forced_high = true;
            if (i == 2) {
                for (int k = 0; k < g.n; k++)
                    if (g.node[k].driving) { // conduction into the short ends with the short
                        int64_t d = t - g.node[k].drive_since;
                        if (d > g.r.max_conduction_ns) g.r.max_conduction_ns = d;
                    }
                g.forced_high = false;
            }
            if (i == 3) g.forced_low = true;
            if (i == 4) g.forced_low = false;
            if (i == 1)
                for (int k = 0; k < g.n; k++)
                    if (g.node[k].driving) g.node[k].drive_since = t;
            update_line(t);
        } else if (ev.type == kEvGlitch) {
            int64_t to = t + p.glitch_ns;
            if (i == 255) {
                g.gflips.add(t, to);
                for (int k = 0; k < g.n; k++) {
                    g.heap.push(t, kEvUartEdge, (uint8_t)k);
                    g.heap.push(to, kEvUartEdge, (uint8_t)k);
                }
                g.heap.push(t + (int64_t)g.rng.expo(bit * bit / (p.ber_global * p.glitch_ns)) + 1, kEvGlitch, 255);
            } else {
                g.node[i].flips.add(t, to);
                g.heap.push(t, kEvUartEdge, (uint8_t)i);
                g.heap.push(to, kEvUartEdge, (uint8_t)i);
                g.heap.push(t + (int64_t)g.rng.expo(bit * bit / (p.ber_local * p.glitch_ns)) + 1, kEvGlitch,
                            (uint8_t)i);
            }
        }
    }
    if (!g.r.ok && !g.r.why[0]) snprintf(g.r.why, sizeof g.r.why, "event queue empty");

    g.r.ctrl_frames = g.node[0].port.mac.stats.tx_ok;
    if (g.hostl.stats.tx_dropped || g.hostl.stats.rx_bad || g.hostl.stats.rx_bad_crc) g.r.host_errors++;
    for (int i = 0; i < g.n; i++) {
        const MacStats& s = g.node[i].port.mac.stats;
        g.r.frames_sent += s.tx_ok;
        g.r.collisions += s.collisions;
        g.r.tx_failed += s.tx_failed;
        g.r.rx_overruns += s.rx_overruns + g.node[i].uart_overruns;
        g.r.shorts += g.node[i].port.mac.short_count;
    }
    g.r.mean_press_latency_ns = g.lat_n ? g.lat_sum / (double)g.lat_n : 0;
    g.r.mean_cmd_latency_ns   = g.cmd_lat_n ? g.cmd_lat_sum / (double)g.cmd_lat_n : 0;
    if (g.r.ok && g.r.host_errors) {
        g.r.ok = false;
        snprintf(g.r.why, sizeof g.r.why, "%ld host link errors", g.r.host_errors);
    }
    if (g.r.ok && g.r.bad_payloads) {
        g.r.ok = false;
        snprintf(g.r.why, sizeof g.r.why, "%ld corrupted payloads accepted", g.r.bad_payloads);
    }
    if (p.verbose)
        for (int i = 0; i < g.n; i++)
            printf("  node %2d: mac overruns %u, uart overruns %ld, rx frames %u, collisions %u\n", i,
                   g.node[i].port.mac.stats.rx_overruns, g.node[i].uart_overruns, g.node[i].port.mac.stats.rx_frames,
                   g.node[i].port.mac.stats.collisions);
    if (!g.r.ok && p.verbose) {
        for (int i = 1; i < g.n; i++) {
            const HostDev& h = g.host[i];
            int missing_cmd = 0;
            for (int s = 0; s < p.messages; s++) missing_cmd += !g.node[i].cmd_seen[s];
            int a = g.ctrl.find(g.node[i].id.device_id);
            printf("  dev %2d addr %2d presses %d/%d counted %d, msgs acked %d/%d, not seen %d, resubmit %d\n", i, a,
                   g.node[i].presses_done, p.presses, h.counted, h.acked, p.messages, missing_cmd, h.resubmit_n);
        }
    }
    return g.r;
}

void print(const Params& p, const Result& r) {
    printf("%s  devices %d, presses %d, messages %d, ber local %.0e global %.0e, clocks +-%.1f%% (controller +-%.1f%%), "
           "%d tick/bit\n",
           r.ok ? "PASS" : "FAIL", p.devices, p.presses, p.messages, p.ber_local, p.ber_global,
           p.clock_spread * 100, p.ctrl_clock * 100, (int)kTicksPerBit);
    if (!r.ok) printf("      reason: %s\n", r.why);
    printf("      assigned after %.2f s, done after %.2f s simulated\n", r.assigned_ns / 1e9, r.done_ns / 1e9);
    printf("      press latency mean %.1f ms, max %.1f ms\n", r.mean_press_latency_ns / 1e6,
           r.max_press_latency_ns / 1e6);
    printf("      frames %ld (controller %ld), collisions %ld, tx failed %ld, rx overruns %ld, no-reply %ld, busy %ld, "
           "restarts %ld\n",
           r.frames_sent, r.ctrl_frames, r.collisions, r.tx_failed, r.rx_overruns, r.no_reply, r.busy, r.restarts);
    if (r.max_conduction_ns) printf("      longest drive into the short: %.1f us\n", r.max_conduction_ns / 1e3);
    if (r.max_cmd_latency_ns)
        printf("      command delay host -> device: mean %.1f ms, max %.1f ms\n", r.mean_cmd_latency_ns / 1e6,
               r.max_cmd_latency_ns / 1e6);
    printf("      %ld events\n", r.events);
}

} // namespace sim

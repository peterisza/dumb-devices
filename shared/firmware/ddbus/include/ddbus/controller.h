// ddbus controller protocol layer for one bus line (bus-protocol.md, section 9).
//
// Main loop only. Address management (identify scans, assign, conflicts,
// restarts), acks for unsolicited statuses, status polling and host messages
// with response retries.
//
// Scheduling (bus-protocol.md section 9, "Sending"): no rounds. A frame goes
// out as soon as a TX slot is free and something is waiting; everything
// waiting at that moment is grouped: identical payloads of one type into
// multicast frames, equal-length payloads of one type into packed frames, the
// rest unicast. A device has at most one message waiting for its reply; the
// next one for it goes as soon as that reply arrives. A reply counts as
// missing once the bus has been idle for 30 ms after its frame (the reply
// access window is 6 + 16 ms, 20 ms after a collision); the message is then
// sent again, up to 3 attempts.
#pragma once

#include "link.h"
#include "port.h"

namespace ddbus {

#ifndef DDBUS_CTRL_EVENTS
#define DDBUS_CTRL_EVENTS 16 // event queue for poll(); 1 is enough with a sink
#endif

constexpr uint8_t kCtrlMaxRequests = 32; // one per device; request bitmaps are uint32_t
constexpr uint8_t kCtrlMaxEvents   = DDBUS_CTRL_EVENTS;
constexpr uint8_t kCtrlAdvertMax   = 47; // stored advertisement: 23 bytes + a 24-byte name
constexpr uint8_t kCtrlAssignQueue = 32;
constexpr uint8_t kCtrlRetries     = 3; // response attempts per message

enum CtrlEventType : uint8_t {
    kCtrlNone = 0,
    kCtrlResult,           // a host message finished: result, tag, reply in data
    kCtrlDeviceAppeared,   // assigned (or found after a controller start); advertisement in data
    kCtrlDeviceRestarted,  // advertised from 0xFE: outputs are off
    kCtrlDeviceMessage,    // unsolicited status, polled status, debug or product message
    kCtrlDeviceMissing,    // no reply to a status poll after the retries
    kCtrlLineProblem,      // line state changed: detail = kLineOk / kLineShorted / kLineStuckLow
    kCtrlLineFull,         // an advertiser could not get an address
    kCtrlLegacyDone,       // a legacy frame went out (or a newer one replaced it): result, tag
    kCtrlBroadcastDone,    // a broadcast with report went out: result (sent), tag
};

enum CtrlResult : uint8_t { kResReply = 0, kResNoReply, kResSent, kResUnknownDevice, kResBusy };

enum SubmitStatus : uint8_t { kSubmitOk = 0, kSubmitFull, kSubmitUnknown };

struct CtrlEvent {
    uint8_t  type;
    uint8_t  result;    // kCtrlResult
    uint8_t  detail;    // kCtrlLineProblem
    uint8_t  addr;      // short address (diagnostics)
    uint16_t tag;       // kCtrlResult
    uint8_t  device_id[8];
    uint8_t  msg_type;  // received message type with the R bit, if any
    uint8_t  len;
    uint8_t  data[link::kMaxData];
};

// Optional event output: when set, events go to fn as they happen instead of
// the queue that poll() returns them from (so a burst of results never
// overflows the queue).
struct CtrlSink {
    void (*fn)(void* ctx, uint8_t line, const CtrlEvent& e);
    void*   ctx;
    uint8_t line;
};

struct CtrlDevice {
    uint8_t id[8];
    uint8_t used;
    uint8_t confirmed; // replied from its address
    uint8_t advert_len;
    uint8_t advert[kCtrlAdvertMax]; // last advertisement, from the protocol version on
};


struct CtrlRequest {
    uint8_t  used;
    uint8_t  internal; // 0 = host message, 1 = status poll, 2 = identify after an unanswered assign
    uint8_t  addr;
    uint8_t  type;     // with the R bit
    uint8_t  len;
    uint8_t  attempts;
    uint8_t  sent;     // in a committed frame: waiting for its reply
    uint8_t  on_bus;   // that frame has gone out; gap is valid
    uint8_t  gap;      // port stream_ends() when the frame had gone out
    uint8_t  held;     // waiting for the rest of its batch
    uint16_t tag;
    uint16_t seq;      // submit order
    uint8_t  data[link::kMaxData];
};

struct ControllerLine {
    Port*       port;
    CtrlDevice  dev[link::kMaxDevices];
    CtrlRequest req[kCtrlMaxRequests];
    CtrlEvent   ev[kCtrlMaxEvents];
    uint8_t     ev_r, ev_n;
    CtrlSink    sink;          // fn == 0: events go to the queue
    uint8_t     ev_staged;     // sink mode: ev[0] is filled and not yet delivered
    uint8_t     assign_q[kCtrlAssignQueue][8];
    uint8_t     assign_n;
    uint8_t     ack_num[link::kMaxDevices];
    uint32_t    ack_due; // bitmap of devices waiting for an ack
    uint8_t     scan_count;   // identify frames answered so far (kScanDone = 0xFF: done)
    uint8_t     scan_new;      // devices found since the last identify frame
    uint8_t     id_state;      // identify frame: 0 none, 1 committed, 2 on the bus: waiting for quiet
    uint8_t     id_gap;
    uint8_t     assign_state;  // assign frame: 0 none, 1 to send, 2 committed, 3 waiting for quiet
    uint8_t     assign_gap;
    uint8_t     assign_frame_n; // the assign frame in flight: up to 6 devices
    uint8_t     assign_frame[6][8];
    uint8_t     assign_addr[6];
    uint8_t     bcast_state;   // 0 none, 1 to send, 2 committed
    uint8_t     bcast_type;
    uint8_t     bcast_len;
    uint8_t     bcast_report;  // report kCtrlBroadcastDone when it has gone out
    uint16_t    bcast_tag;
    uint8_t     bcast_data[link::kMaxData];
    uint8_t     group_next;    // next index into group_mask (cyclic)
    uint32_t    group_mask[kCtrlMaxRequests]; // requests in each committed frame
    uint8_t     last_line;
    uint8_t     poll_next;     // next address to poll
    uint16_t    seq_next;
    uint32_t    poll_period_ms;
    uint32_t    poll_at;
    uint32_t    bus_since_ms;  // the bus has had no 50 ms idle gap since then
    uint32_t    yield_from;    // yielding to the devices since then (0 = not yielding)
    uint32_t    now;
#if DDBUS_LEGACY
    uint8_t     legacy_state;  // 0 none, 1 to send, 3 committed
    uint8_t     legacy_len;
    uint16_t    legacy_tag;
    uint8_t     legacy_data[kMaxFrame];
    uint8_t     legacy_next_len; // a newer frame that arrived while one was going out (0 = none)
    uint16_t    legacy_next_tag;
    uint8_t     legacy_next[kMaxFrame];
#endif

    void init(Port* p, uint32_t now_ms, uint32_t poll_period_ms_ = 300000);

    // Main loop: call often. Returns kCtrlNone or fills e with the next event.
    bool poll(uint32_t now_ms, CtrlEvent& e);

    // Host message to a device, by device ID. type includes the R bit. A held
    // message waits for release() (the rest of its batch) before it is sent.
    SubmitStatus submit(const uint8_t device_id[8], uint8_t type, const uint8_t* data, uint8_t len,
                        uint16_t tag, bool held = false);

    // Releases held messages whose tag matches: (tag & mask) == value.
    void release(uint16_t mask, uint16_t value);

    // Broadcast to every device on the line, without R. False if one is still waiting.
    // With report, kCtrlBroadcastDone carries tag once the frame has gone out.
    bool broadcast(uint8_t type, const uint8_t* data, uint8_t len, bool report = false, uint16_t tag = 0);

#if DDBUS_LEGACY
    // Legacy lighting frame (bus-protocol.md, section 12), complete with its
    // CRC-8: sent before anything else waiting, with 6 ms of idle bus before and after.
    // A newer frame replaces one still waiting (that one is reported as sent);
    // one arriving while a frame is going out is sent after it. False if the
    // frame is invalid.
    bool legacy(const uint8_t* frame, uint8_t len, uint16_t tag);
#endif

    // Free request slots (for flow control in the host layer).
    uint8_t free_requests() const;

    // Rescan: identify frames as after a start.
    void rescan() { scan_count = 0; }

    int8_t find(const uint8_t device_id[8]) const;
    uint8_t device_count() const;

    // internal
    void       handle_rx(const link::Message& m);
    void       settle();         // replies that will not come any more; scan and assign steps
    void       missing(uint8_t i); // request i got no reply
    bool       feed();
    CtrlEvent* push(uint8_t type);
    void       flush();
    bool       next_frame(TxSlot* s, uint8_t& tag);
    bool       ready(uint8_t i) const; // request i may go out now
    int8_t     free_addr() const;
    int8_t     request_for(uint8_t addr) const;
    bool       queue_assign(const uint8_t id[8]); // true if newly queued
    void       forget(uint8_t addr);
    void       add_internal(uint8_t addr, uint8_t kind, uint8_t type);
};

} // namespace ddbus

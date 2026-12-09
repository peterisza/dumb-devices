// ddbus device protocol layer (bus-protocol.md, sections 4-8, device side).
//
// Main loop only. Handles identify, assign, get status, acks, reset, all
// outputs off, enter update mode, replies, unsolicited statuses and advertising, and returns
// what the application has to act on.
#pragma once

#include "link.h"
#include "port.h"

namespace ddbus {

struct Identity {
    uint8_t     device_id[8];
    uint8_t     vendor_id[8];
    uint16_t    product_id;
    uint8_t     hw_version;
    uint16_t    fw_version;
    const char* name;     // UTF-8, not terminated
    uint8_t     name_len; // at most 24
};

enum DeviceEvent : uint8_t {
    kDevNone = 0,
    kDevCommand,     // product command in the Message; apply it, then call poll() again soon
    kDevReset,       // reset: the device is unassigned now; restart the application
    kDevAllOff,      // all outputs to their safe state (also when the address was lost)
    kDevDebug,       // debug on/off changed, see Device::debug
    kDevLineWarning, // Device::warning changed (0, 0x06 or 0x08); include it in the error code
    kDevEnterUpdate, // enter update mode for this product: request it from the bootloader and restart
                     // (ddboot_request_update); any status reply has gone out already
};

// Device ID from the MCU's unique ID: FNV-1a 64 (bus-protocol.md section 4),
// written with shifts and adds only, so it needs no runtime library. Little-endian.
void device_id_from_uid(const uint8_t* uid, uint8_t n, uint8_t out[8]);

// Random seed from a device ID (for PortConfig::seed and the device itself).
inline uint32_t seed_from_id(const uint8_t id[8]) {
    uint32_t s = 0x811C9DC5u;
    for (uint8_t i = 0; i < 8; i++) s = (s ^ id[i]) * 16777619u;
    return s ? s : 1;
}

struct Device {
    Port*           port;
    const Identity* id;
    uint8_t*        status;     // application's status bytes: error code, current, temperature, product data
    uint8_t         status_len;
    int8_t          addr;       // -1 = unassigned
    uint8_t         status_num;
    uint8_t         reply;      // reply due: kReplyNone / kReplyStatus / kReplyAdvert
    uint8_t         unsol;      // an unsolicited status is due
    uint8_t         wait_ack;   // sent, waiting for the ack
    uint8_t         ack_gaps;   // port stream_ends() when the status was sent
    uint8_t         sent_num;   // status number of the unsolicited status in the TX slot
    uint8_t         attempts;   // response attempts for the current status
    uint8_t         slot_kind;  // what is in the TX slot
    uint8_t         hold_rx;    // the last returned Message still points into the RX frame
    uint8_t         debug;      // debug output requested by the controller
    uint8_t         warning;    // line warning: 0, 0x06 (shorted to 24 V) or 0x08 (stuck low)
    uint8_t         warning_changed;
    uint8_t         update;     // enter update mode received; reported once the reply is out
    uint16_t        seen_short;
    uint16_t        seen_stuck;
    uint32_t        warning_until;
    uint32_t        adv_next;
    uint32_t        adv_interval;
    uint32_t        rng;

    // status_bytes: at least 4 (error code, supply current, temperature),
    // at most 58. The application keeps them up to date.
    void init(Port* p, const Identity* identity, uint8_t* status_bytes, uint8_t n, uint32_t now_ms);

    // Call often from the main loop (at least every few ms while the bus is busy).
    DeviceEvent poll(uint32_t now_ms, link::Message& m);

    // The reported state changed for a reason other than a frame from the
    // controller (button press, fault...). Do not call it for changes a command
    // caused. Measured values alone do not count.
    void state_changed();

    // Sends a product message (type 0x80-0xBF) or debug message (0x02) without R.
    // Returns false if the device is unassigned or busy.
    bool send(uint8_t type, const uint8_t* data, uint8_t len);

  private:
    DeviceEvent handle(const link::Message& m, uint32_t now);
    void        unassign(uint32_t now);
    void        fail_attempt();
    void        build_next(uint32_t now);
    void        build_status(TxSlot* s, bool with_r, uint8_t access);
    void        build_advert(TxSlot* s, uint8_t access);
};

} // namespace ddbus

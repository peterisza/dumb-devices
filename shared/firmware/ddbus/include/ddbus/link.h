// ddbus link layer: checks and builds frames (bus-protocol.md, sections 1-2).
//
// Stateless functions: everything comes in as arguments, nothing is kept
// between calls, so any number of ports can share them.
#pragma once

#include "config.h"

namespace ddbus {
namespace link {

// Frame layout
constexpr uint8_t kLenOffset   = 64; // length field = total length + 64
constexpr uint8_t kHeader      = 3;  // length, address, type
constexpr uint8_t kCrcSize     = 2;
constexpr uint8_t kMinFrame    = kHeader + kCrcSize;
constexpr uint8_t kMaxData     = kMaxFrame - kMinFrame;    // 59
constexpr uint8_t kBitmapSize  = 4;

// Address field
constexpr uint8_t kAddrPacked     = 0x7C;
constexpr uint8_t kAddrMulticast  = 0x7D;
constexpr uint8_t kAddrBroadcast  = 0x7F;
constexpr uint8_t kAddrBackward   = 0x80; // | short address
constexpr uint8_t kAddrUnassigned = 0xFE;
constexpr uint8_t kMaxDevices     = 32;

// Message type
constexpr uint8_t kTypeR       = 0x40; // reply required
constexpr uint8_t kTypeProduct = 0x80;

// Forward message types (controller -> device)
constexpr uint8_t kGetStatus = 0x00;
constexpr uint8_t kIdentify  = 0x01;
constexpr uint8_t kAssign    = 0x02;
constexpr uint8_t kReset     = 0x04;
constexpr uint8_t kAllOff    = 0x05;
constexpr uint8_t kDebugOnOff = 0x06;
constexpr uint8_t kAck       = 0x07;
constexpr uint8_t kEnterUpdate  = 0x08; // data: vendor ID (8), product ID (2), hardware version (1)
constexpr uint8_t kFirmwareData = 0x09; // broadcast, for the bootloaders only (shared/firmware/ddboot)

// Backward message types (device -> controller)
constexpr uint8_t kStatus        = 0x00;
constexpr uint8_t kAdvertisement = 0x01;
constexpr uint8_t kDebug         = 0x02;

constexpr uint8_t kProtocolVersion = 1;

enum Verdict : uint8_t {
    kOk = 0,
    kNotForUs,  // valid, but not addressed to this node
    kTooShort,
    kBadLength, // length field does not match the received byte count
    kBadCrc,
    kLegacy,    // legacy lighting frame (first byte < 64)
    kInvalid,   // valid CRC but malformed (reserved address, bad packed size...)
};

// A received message. data points into the received frame.
struct Message {
    uint8_t        addr;  // address field as received
    uint8_t        type;  // message type without the R bit
    uint8_t        reply; // 1 = R flag set
    uint8_t        len;   // data length (this device's entry for packed frames)
    const uint8_t* data;
};

uint16_t crc16(const uint8_t* d, uint8_t n);
uint8_t  popcount32(uint32_t v);

inline uint32_t get_u32(const uint8_t* p) {
    return (uint32_t)p[0] | ((uint32_t)p[1] << 8) | ((uint32_t)p[2] << 16) | ((uint32_t)p[3] << 24);
}
inline void put_u32(uint8_t* p, uint32_t v) {
    p[0] = (uint8_t)v; p[1] = (uint8_t)(v >> 8); p[2] = (uint8_t)(v >> 16); p[3] = (uint8_t)(v >> 24);
}
inline void put_u16(uint8_t* p, uint16_t v) { p[0] = (uint8_t)v; p[1] = (uint8_t)(v >> 8); }
inline uint16_t get_u16(const uint8_t* p) { return (uint16_t)(p[0] | (p[1] << 8)); }

// Checks the length field and the CRC.
Verdict check(const uint8_t* f, uint8_t n);

// Device side: checks the frame and whether it is meant for a device with
// short address my_addr (-1 = unassigned). On kOk, m holds the message; for a
// packed frame, m.data/m.len are this device's entry.
Verdict rx_device(const uint8_t* f, uint8_t n, int8_t my_addr, Message& m);

// Controller side: accepts backward frames only. m.addr is the sender's
// address field (0x80 | address, or 0xFE).
Verdict rx_controller(const uint8_t* f, uint8_t n, Message& m);

// Building. Write the address at f[1], the type at f[2] and the data from
// f[3], then call seal() with the number of bytes written so far (3 + data
// length). seal() writes the length field and the CRC and returns the total
// frame length.
uint8_t seal(uint8_t* f, uint8_t n_without_crc);

// Copies data and seals. Returns the frame length, or 0 if it does not fit.
uint8_t build(uint8_t* f, uint8_t addr, uint8_t type, const uint8_t* data, uint8_t len);

// Packed frame: bitmap, then one entry of entry_len bytes per set bit, in
// ascending address order (entries holds them back to back). Returns the
// frame length, or 0 if it does not fit or the bitmap is empty.
uint8_t build_packed(uint8_t* f, uint32_t bitmap, uint8_t type, const uint8_t* entries,
                     uint8_t entry_len);

// Multicast frame: bitmap and one shared payload.
uint8_t build_multicast(uint8_t* f, uint32_t bitmap, uint8_t type, const uint8_t* data,
                        uint8_t len);

// Byte copy without memcpy (the device firmware links without libc).
inline void copy(uint8_t* dst, const uint8_t* src, uint8_t n) {
    for (uint8_t i = 0; i < n; i++) dst[i] = src[i];
}
inline bool equal(const uint8_t* a, const uint8_t* b, uint8_t n) {
    for (uint8_t i = 0; i < n; i++)
        if (a[i] != b[i]) return false;
    return true;
}

} // namespace link
} // namespace ddbus

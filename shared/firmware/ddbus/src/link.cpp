#include "ddbus/link.h"

namespace ddbus {
namespace link {

// CRC-16/CCITT-FALSE: poly 0x1021, init 0xFFFF, no reflection, xorout 0.
// Bitwise: small code, and at 10,000 baud there is plenty of time.
uint16_t crc16(const uint8_t* d, uint8_t n) {
    uint16_t crc = 0xFFFF;
    for (uint8_t i = 0; i < n; i++) {
        crc ^= (uint16_t)(d[i] << 8);
        for (uint8_t b = 0; b < 8; b++)
            crc = (crc & 0x8000) ? (uint16_t)((crc << 1) ^ 0x1021) : (uint16_t)(crc << 1);
    }
    return crc;
}

uint8_t popcount32(uint32_t v) {
    uint8_t c = 0;
    while (v) {
        v &= v - 1;
        c++;
    }
    return c;
}

Verdict check(const uint8_t* f, uint8_t n) {
    if (n == 0) return kTooShort;
    if (f[0] < kLenOffset) return kLegacy;
    if (n < kMinFrame) return kTooShort;
    if ((uint8_t)(f[0] - kLenOffset) != n) return kBadLength;
    if (crc16(f, (uint8_t)(n - kCrcSize)) != get_u16(f + n - kCrcSize)) return kBadCrc;
    return kOk;
}

static void fill(Message& m, const uint8_t* f, uint8_t n) {
    m.addr  = f[1];
    m.type  = (uint8_t)(f[2] & ~kTypeR);
    m.reply = (f[2] & kTypeR) ? 1 : 0;
    m.data  = f + kHeader;
    m.len   = (uint8_t)(n - kMinFrame);
}

Verdict rx_device(const uint8_t* f, uint8_t n, int8_t my_addr, Message& m) {
    Verdict v = check(f, n);
    if (v != kOk) return v;
    fill(m, f, n);
    uint8_t a = m.addr;
    if (a & kAddrBackward) return kNotForUs; // devices ignore backward frames
    if (a < kMaxDevices) return (my_addr == (int8_t)a) ? kOk : kNotForUs;
    if (a == kAddrBroadcast) return kOk;
    if (a != kAddrPacked && a != kAddrMulticast) return kInvalid;

    if (m.len < kBitmapSize) return kInvalid;
    uint32_t bitmap = get_u32(m.data);
    uint8_t  count  = popcount32(bitmap);
    if (count == 0) return kInvalid;
    uint8_t payload = (uint8_t)(m.len - kBitmapSize);
    const uint8_t* p = m.data + kBitmapSize;

    if (a == kAddrPacked) {
        // Entry size = payload / count, without a division instruction.
        uint8_t entry = 0, rest = payload;
        while (rest >= count) {
            rest = (uint8_t)(rest - count);
            entry++;
        }
        if (rest != 0) return kInvalid;
        if (my_addr < 0 || !((bitmap >> my_addr) & 1)) return kNotForUs;
        uint8_t index = popcount32(bitmap & ((1UL << my_addr) - 1));
        uint8_t off = 0;
        for (uint8_t i = 0; i < index; i++) off = (uint8_t)(off + entry);
        m.data = p + off;
        m.len  = entry;
        return kOk;
    }

    // Multicast
    if (my_addr < 0 || !((bitmap >> my_addr) & 1)) return kNotForUs;
    m.data = p;
    m.len  = payload;
    return kOk;
}

Verdict rx_controller(const uint8_t* f, uint8_t n, Message& m) {
    Verdict v = check(f, n);
    if (v != kOk) return v;
    fill(m, f, n);
    if (!(m.addr & kAddrBackward)) return kNotForUs;
    if (m.addr != kAddrUnassigned && m.addr >= (kAddrBackward | kMaxDevices)) return kInvalid;
    return kOk;
}

uint8_t seal(uint8_t* f, uint8_t n_without_crc) {
    uint8_t n = (uint8_t)(n_without_crc + kCrcSize);
    f[0] = (uint8_t)(n + kLenOffset);
    put_u16(f + n_without_crc, crc16(f, n_without_crc));
    return n;
}

uint8_t build(uint8_t* f, uint8_t addr, uint8_t type, const uint8_t* data, uint8_t len) {
    if (len > kMaxData) return 0;
    f[1] = addr;
    f[2] = type;
    copy(f + kHeader, data, len);
    return seal(f, (uint8_t)(kHeader + len));
}

uint8_t build_packed(uint8_t* f, uint32_t bitmap, uint8_t type, const uint8_t* entries,
                     uint8_t entry_len) {
    uint8_t count = popcount32(bitmap);
    if (count == 0) return 0;
    uint16_t payload = (uint16_t)count * entry_len;
    if (payload + kBitmapSize > kMaxData) return 0;
    f[1] = kAddrPacked;
    f[2] = type;
    put_u32(f + kHeader, bitmap);
    copy(f + kHeader + kBitmapSize, entries, (uint8_t)payload);
    return seal(f, (uint8_t)(kHeader + kBitmapSize + payload));
}

uint8_t build_multicast(uint8_t* f, uint32_t bitmap, uint8_t type, const uint8_t* data,
                        uint8_t len) {
    if (bitmap == 0 || len + kBitmapSize > kMaxData) return 0;
    f[1] = kAddrMulticast;
    f[2] = type;
    put_u32(f + kHeader, bitmap);
    copy(f + kHeader + kBitmapSize, data, len);
    return seal(f, (uint8_t)(kHeader + kBitmapSize + len));
}

} // namespace link
} // namespace ddbus

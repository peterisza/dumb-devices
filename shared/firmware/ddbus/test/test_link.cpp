#include "check.h"
#include "ddbus/link.h"

using namespace ddbus;
using namespace ddbus::link;

static uint8_t make_unicast(uint8_t* f, uint8_t addr, uint8_t type, const char* data) {
    uint8_t n = 0;
    while (data[n]) n++;
    return build(f, addr, type, (const uint8_t*)data, n);
}

void test_link() {
    // CRC-16/CCITT-FALSE check value
    CHECK_EQ(crc16((const uint8_t*)"123456789", 9), 0x29B1);
    CHECK_EQ(popcount32(0), 0);
    CHECK_EQ(popcount32(0xFFFFFFFFu), 32);
    CHECK_EQ(popcount32(0x80000001u), 2);

    uint8_t f[kMaxFrame];
    Message m;

    // Build and check a unicast frame
    uint8_t n = make_unicast(f, 5, 0x81 | kTypeR, "abc");
    CHECK_EQ(n, 8);
    CHECK_EQ(f[0], 8 + 64);
    CHECK_EQ(check(f, n), kOk);
    CHECK_EQ(rx_device(f, n, 5, m), kOk);
    CHECK_EQ(m.type, 0x81);
    CHECK_EQ(m.reply, 1);
    CHECK_EQ(m.len, 3);
    CHECK_EQ(m.data[0], 'a');
    CHECK_EQ(rx_device(f, n, 6, m), kNotForUs);
    CHECK_EQ(rx_device(f, n, -1, m), kNotForUs);

    // CRC is little-endian at the end
    uint16_t crc = crc16(f, (uint8_t)(n - 2));
    CHECK_EQ(f[n - 2], crc & 0xFF);
    CHECK_EQ(f[n - 1], crc >> 8);

    // Every single bit flip is caught
    int caught = 0, total = 0;
    for (uint8_t i = 0; i < n; i++)
        for (uint8_t b = 0; b < 8; b++) {
            f[i] ^= (uint8_t)(1 << b);
            if (check(f, n) != kOk) caught++;
            total++;
            f[i] ^= (uint8_t)(1 << b);
        }
    CHECK_EQ(caught, total);

    // Length and size errors
    CHECK_EQ(check(f, (uint8_t)(n - 1)), kBadLength);
    CHECK_EQ(check(f, 0), kTooShort);
    uint8_t shortf[3] = {67, 1, 2};
    CHECK_EQ(check(shortf, 3), kTooShort);
    uint8_t legacy[4] = {3, 1, 2, 3};
    CHECK_EQ(check(legacy, 4), kLegacy);

    // Data limit
    uint8_t big[kMaxData + 1] = {0};
    CHECK_EQ(build(f, 1, 0x80, big, kMaxData), kMaxFrame);
    CHECK_EQ(build(f, 1, 0x80, big, kMaxData + 1), 0);

    // Broadcast reaches assigned and unassigned devices
    n = make_unicast(f, kAddrBroadcast, kIdentify | kTypeR, "");
    CHECK_EQ(rx_device(f, n, -1, m), kOk);
    CHECK_EQ(rx_device(f, n, 31, m), kOk);
    CHECK_EQ(m.len, 0);

    // Backward frames are ignored by devices, accepted by the controller
    n = make_unicast(f, kAddrBackward | 3, kStatus, "xy");
    CHECK_EQ(rx_device(f, n, 3, m), kNotForUs);
    CHECK_EQ(rx_controller(f, n, m), kOk);
    CHECK_EQ(m.addr, 0x83);
    n = make_unicast(f, kAddrUnassigned, kAdvertisement, "z");
    CHECK_EQ(rx_controller(f, n, m), kOk);
    n = make_unicast(f, 0xA5, kStatus, "z");
    CHECK_EQ(rx_controller(f, n, m), kInvalid);
    n = make_unicast(f, 2, 0x80, "z");
    CHECK_EQ(rx_controller(f, n, m), kNotForUs);

    // Reserved forward address
    n = make_unicast(f, 0x40, 0x80, "z");
    CHECK_EQ(rx_device(f, n, 3, m), kInvalid);

    // Packed: devices 0, 3, 31 with 2-byte entries
    uint32_t bitmap     = (1u << 0) | (1u << 3) | (1u << 31);
    uint8_t  entries[6] = {10, 11, 30, 31, 70, 71};
    n                   = build_packed(f, bitmap, 0x82, entries, 2);
    CHECK_EQ(n, 3 + 4 + 6 + 2);
    CHECK_EQ(rx_device(f, n, 0, m), kOk);
    CHECK_EQ(m.len, 2);
    CHECK_EQ(m.data[0], 10);
    CHECK_EQ(rx_device(f, n, 3, m), kOk);
    CHECK_EQ(m.data[1], 31);
    CHECK_EQ(rx_device(f, n, 31, m), kOk);
    CHECK_EQ(m.data[0], 70);
    CHECK_EQ(rx_device(f, n, 4, m), kNotForUs);
    CHECK_EQ(rx_device(f, n, -1, m), kNotForUs);

    // Packed with a size that does not divide evenly is invalid
    f[1] = kAddrPacked;
    f[2] = 0x82;
    put_u32(f + 3, bitmap);
    f[7] = 1; f[8] = 2; f[9] = 3; f[10] = 4; // 4 bytes for 3 devices
    n    = seal(f, 11);
    CHECK_EQ(rx_device(f, n, 0, m), kInvalid);

    // Packed with every device and 1-byte entries
    uint8_t all[32];
    for (uint8_t i = 0; i < 32; i++) all[i] = (uint8_t)(100 + i);
    n = build_packed(f, 0xFFFFFFFFu, 0x80, all, 1);
    for (int8_t a = 0; a < 32; a++) {
        CHECK_EQ(rx_device(f, n, a, m), kOk);
        CHECK_EQ(m.data[0], 100 + a);
    }
    CHECK_EQ(build_packed(f, 0xFFFFFFFFu, 0x80, all, 2), 0); // 64 + 4 bytes do not fit
    CHECK_EQ(build_packed(f, 0, 0x80, all, 1), 0);

    // Multicast
    n = build_multicast(f, (1u << 7) | (1u << 9), 0x83 | kTypeR, (const uint8_t*)"hi", 2);
    CHECK_EQ(rx_device(f, n, 9, m), kOk);
    CHECK_EQ(m.len, 2);
    CHECK_EQ(m.data[1], 'i');
    CHECK_EQ(m.reply, 1);
    CHECK_EQ(rx_device(f, n, 8, m), kNotForUs);
}

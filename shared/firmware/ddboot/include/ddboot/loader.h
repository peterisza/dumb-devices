// ddboot: the receive-only bootloader core (bus-protocol.md section 13).
//
// Portable: it knows the frame and image formats, collects chunks into whole
// flash pages and checks the image, and leaves the flash, the bus receiver
// and the timing to the port (src/py32f002b.cpp) or a test. No libc, no
// static data with initializers, no heap.
#pragma once

#include <stdint.h>

namespace ddboot {

constexpr uint8_t  kChunk         = 32;  // image bytes per firmware data frame
constexpr uint16_t kPage          = 128; // flash page, programmed whole
constexpr uint8_t  kChunksPerPage = kPage / kChunk;
constexpr uint8_t  kFirmwareData  = 0x09; // forward message type, never with R
constexpr uint8_t  kAddrBroadcast = 0x7F;
constexpr uint8_t  kDataLen       = 51;           // vendor 8, product 2, hw 1, length 2, CRC-32 4, chunk 2, data 32
constexpr uint8_t  kFrameLen      = 3 + kDataLen + 2; // 56: length, address, type, data, CRC-16
constexpr uint32_t kRecordMagic   = 0x31424444u;  // "DDB1"

#ifndef DDBOOT_SLOTS
#define DDBOOT_SLOTS 8 // pages collected at the same time
#endif
#ifndef DDBOOT_MAX_PAGES
#define DDBOOT_MAX_PAGES 176 // application area, pages (PY32F002B: 167)
#endif

struct Identity {
    uint8_t  vendor_id[8];
    uint16_t product_id;
    uint8_t  hw_version;
};

// Flash access, provided by the port. The image record is one page:
// magic (4), image length in chunks (2), 0xFFFF (2), CRC-32 (4), ~CRC-32 (4),
// the rest 0xFF.
struct Flash {
    const uint8_t* app;      // memory-mapped application area
    uint32_t       app_size; // bytes, a multiple of kPage, at most DDBOOT_MAX_PAGES pages
    const uint8_t* record;   // memory-mapped image record page
    void (*erase)();                                        // the record page first, then the application area
    void (*program)(uint32_t offset, const uint32_t* page); // one erased page of the application area
    void (*program_record)(const uint32_t* page);
};

// CRC-32/ISO-HDLC (zlib): reflected 0x04C11DB7, init and xorout 0xFFFFFFFF.
uint32_t crc32(const uint8_t* d, uint32_t n);

// CRC-16/CCITT-FALSE, as in bus-protocol.md section 1.
uint16_t crc16(const uint8_t* d, uint8_t n);

// The record is valid and the application area matches its CRC-32.
bool app_intact(const Flash& f);

enum Result : uint8_t {
    kIgnored = 0, // not a firmware data frame for this product
    kAccepted,    // a chunk of the image (new, or one already stored)
    kStartApp,    // the image is complete and checked, or already installed: restart into it
};

struct Loader {
    struct Slot {
        uint32_t data[kPage / 4];
        uint16_t page;
        uint8_t  mask; // chunks received, bit n = chunk n of the page
        uint8_t  used;
    };

    const Identity* id;
    const Flash*    flash;
    uint8_t         intact;  // the installed application is intact
    uint8_t         started; // collecting an image: the old application is erased
    uint16_t        length;  // image being collected, chunks
    uint32_t        crc;
    uint16_t        pages_left;
    uint8_t         evict; // next slot to give up when all are in use
    uint8_t         written[(DDBOOT_MAX_PAGES + 7) / 8];
    Slot            slot[DDBOOT_SLOTS];
    uint16_t        erases; // diagnostics: times the application area was erased

    void init(const Identity* identity, const Flash* f, bool app_is_intact);

    // A received frame, as on the bus (length field to CRC-16).
    Result frame(const uint8_t* f, uint8_t n);

  private:
    void   begin(uint16_t len, uint32_t c);
    Result store(uint16_t chunk, const uint8_t* d);
    Result finish();
};

} // namespace ddboot

#include "ddboot/loader.h"

namespace ddboot {

namespace {

inline uint16_t get_u16(const uint8_t* p) { return (uint16_t)(p[0] | (p[1] << 8)); }
inline uint32_t get_u32(const uint8_t* p) {
    return (uint32_t)p[0] | ((uint32_t)p[1] << 8) | ((uint32_t)p[2] << 16) | ((uint32_t)p[3] << 24);
}

// Record fields, read byte by byte (no alignment assumptions).
inline uint32_t rec_magic(const uint8_t* r) { return get_u32(r); }
inline uint16_t rec_length(const uint8_t* r) { return get_u16(r + 4); }
inline uint32_t rec_crc(const uint8_t* r) { return get_u32(r + 8); }
inline uint32_t rec_check(const uint8_t* r) { return get_u32(r + 12); }

bool record_valid(const Flash& f) {
    const uint8_t* r = f.record;
    uint16_t       n = rec_length(r);
    return rec_magic(r) == kRecordMagic && rec_check(r) == ~rec_crc(r) && n != 0 &&
           (uint32_t)n * kChunk <= f.app_size;
}

} // namespace

uint32_t crc32(const uint8_t* d, uint32_t n) {
    uint32_t c = 0xFFFFFFFFu;
    for (uint32_t i = 0; i < n; i++) {
        c ^= d[i];
        for (uint8_t b = 0; b < 8; b++) c = (c >> 1) ^ (0xEDB88320u & (0u - (c & 1u)));
    }
    return ~c;
}

uint16_t crc16(const uint8_t* d, uint8_t n) {
    uint16_t c = 0xFFFF;
    for (uint8_t i = 0; i < n; i++) {
        c ^= (uint16_t)(d[i] << 8);
        for (uint8_t b = 0; b < 8; b++) c = (c & 0x8000) ? (uint16_t)((c << 1) ^ 0x1021) : (uint16_t)(c << 1);
    }
    return c;
}

bool app_intact(const Flash& f) {
    if (!record_valid(f)) return false;
    return crc32(f.app, (uint32_t)rec_length(f.record) * kChunk) == rec_crc(f.record);
}

void Loader::init(const Identity* identity, const Flash* f, bool app_is_intact) {
    id         = identity;
    flash      = f;
    intact     = app_is_intact ? 1 : 0;
    started    = 0;
    length     = 0;
    crc        = 0;
    pages_left = 0;
    evict      = 0;
    erases     = 0;
    for (uint8_t i = 0; i < DDBOOT_SLOTS; i++) slot[i].used = 0;
}

Result Loader::frame(const uint8_t* f, uint8_t n) {
    // A firmware data frame: broadcast, type 0x09 without R, exact length.
    if (n != kFrameLen || f[0] != (uint8_t)(n + 64) || f[1] != kAddrBroadcast || f[2] != kFirmwareData)
        return kIgnored;
    if (crc16(f, (uint8_t)(n - 2)) != get_u16(f + n - 2)) return kIgnored;
    const uint8_t* d = f + 3;
    for (uint8_t i = 0; i < 8; i++)
        if (d[i] != id->vendor_id[i]) return kIgnored;
    if (get_u16(d + 8) != id->product_id || d[10] != id->hw_version) return kIgnored;

    uint16_t len   = get_u16(d + 11);
    uint32_t c     = get_u32(d + 13);
    uint16_t chunk = get_u16(d + 17);
    if (len == 0 || (uint32_t)len * kChunk > flash->app_size || chunk >= len) return kIgnored;

    if (!started || len != length || c != crc) {
        // The installed image again: nothing to do.
        if (intact && rec_length(flash->record) == len && rec_crc(flash->record) == c) return kStartApp;
        begin(len, c);
    }
    return store(chunk, d + 19);
}

void Loader::begin(uint16_t len, uint32_t c) {
    flash->erase(); // the record first: from here on the old application is gone
    erases++;
    intact     = 0;
    started    = 1;
    length     = len;
    crc        = c;
    pages_left = (uint16_t)((len + kChunksPerPage - 1) / kChunksPerPage);
    evict      = 0;
    for (uint8_t i = 0; i < sizeof written; i++) written[i] = 0;
    for (uint8_t i = 0; i < DDBOOT_SLOTS; i++) slot[i].used = 0;
}

Result Loader::store(uint16_t chunk, const uint8_t* d) {
    uint16_t page = (uint16_t)(chunk / kChunksPerPage);
    uint8_t  bit  = (uint8_t)(1u << (chunk % kChunksPerPage));
    if (written[page >> 3] & (1u << (page & 7))) return kAccepted; // already in flash

    Slot* s    = 0;
    Slot* free = 0;
    for (uint8_t i = 0; i < DDBOOT_SLOTS; i++) {
        if (slot[i].used && slot[i].page == page) s = &slot[i];
        if (!slot[i].used && !free) free = &slot[i];
    }
    if (!s) {
        // A new page: a free slot, or the oldest one (its chunks come again in the next pass).
        s = free;
        if (!s) {
            s     = &slot[evict];
            evict = (uint8_t)((evict + 1) % DDBOOT_SLOTS);
        }
        s->used = 1;
        s->page = page;
        s->mask = 0;
        for (uint8_t i = 0; i < kPage / 4; i++) s->data[i] = 0xFFFFFFFFu; // padding after the image end
    }
    if (!(s->mask & bit)) {
        uint8_t* p = (uint8_t*)s->data + (chunk % kChunksPerPage) * kChunk;
        for (uint8_t i = 0; i < kChunk; i++) p[i] = d[i];
        s->mask |= bit;
    }

    // Chunks of this page that belong to the image (the last page may be short).
    uint16_t in_page = (uint16_t)(length - page * kChunksPerPage);
    uint8_t  need    = in_page >= kChunksPerPage ? (uint8_t)((1u << kChunksPerPage) - 1) : (uint8_t)((1u << in_page) - 1);
    if ((s->mask & need) != need) return kAccepted;

    flash->program((uint32_t)page * kPage, s->data);
    s->used = 0;
    written[page >> 3] |= (uint8_t)(1u << (page & 7));
    if (--pages_left) return kAccepted;
    return finish();
}

Result Loader::finish() {
    started = 0; // whatever happens, the next frame starts from a known state
    if (crc32(flash->app, (uint32_t)length * kChunk) != crc) return kAccepted; // erased and collected again
    uint32_t r[kPage / 4];
    for (uint8_t i = 0; i < kPage / 4; i++) r[i] = 0xFFFFFFFFu;
    r[0] = kRecordMagic;
    r[1] = 0xFFFF0000u | length;
    r[2] = crc;
    r[3] = ~crc;
    flash->program_record(r);
    intact = record_valid(*flash) && rec_crc(flash->record) == crc;
    return intact ? kStartApp : kAccepted;
}

} // namespace ddboot

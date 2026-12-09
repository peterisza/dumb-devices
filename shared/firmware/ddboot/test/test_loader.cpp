// Host tests of the bootloader core against a simulated flash. Frames are
// built with the ddbus link layer, as the controller sends them.
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

#include "ddboot/loader.h"
#include "ddbus/link.h"

using namespace ddboot;

static int g_pass, g_fail;
#define CHECK(c)                                                                   \
    do {                                                                           \
        if (c) g_pass++;                                                           \
        else {                                                                     \
            g_fail++;                                                              \
            printf("FAIL %s:%d: %s\n", __FILE__, __LINE__, #c);                    \
        }                                                                          \
    } while (0)
#define CHECK_EQ(a, b)                                                                                    \
    do {                                                                                                  \
        long long va_ = (long long)(a), vb_ = (long long)(b);                                             \
        if (va_ == vb_) g_pass++;                                                                         \
        else {                                                                                            \
            g_fail++;                                                                                     \
            printf("FAIL %s:%d: %s == %s (%lld != %lld)\n", __FILE__, __LINE__, #a, #b, va_, vb_);        \
        }                                                                                                 \
    } while (0)

// ---------------------------------------------------------------- simulated flash

constexpr uint32_t kAppSize = 167 * kPage; // as on the PY32F002B

struct SimFlash {
    uint8_t app[kAppSize];
    uint8_t record[kPage];
    int     erases, programs, bad_programs;
    int     corrupt_next; // flip a bit in the next programmed page
} g_sim;

static void sim_erase() {
    memset(g_sim.record, 0xFF, kPage);
    memset(g_sim.app, 0xFF, kAppSize);
    g_sim.erases++;
}
static void sim_program_to(uint8_t* dst, const uint32_t* page) {
    for (uint32_t i = 0; i < kPage; i++)
        if (dst[i] != 0xFF) g_sim.bad_programs++; // the PY32 programs erased pages only
    memcpy(dst, page, kPage);
    if (g_sim.corrupt_next) {
        dst[5] ^= 0x10;
        g_sim.corrupt_next = 0;
    }
    g_sim.programs++;
}
static void sim_program(uint32_t offset, const uint32_t* page) {
    CHECK(offset % kPage == 0 && offset + kPage <= kAppSize);
    sim_program_to(g_sim.app + offset, page);
}
static void sim_program_record(const uint32_t* page) { sim_program_to(g_sim.record, page); }

static const Flash kFlash = {g_sim.app, kAppSize, g_sim.record, sim_erase, sim_program, sim_program_record};

static void sim_reset(uint8_t fill) {
    memset(&g_sim, 0, sizeof g_sim);
    memset(g_sim.app, fill, kAppSize); // an old application, or garbage
    memset(g_sim.record, fill, kPage);
}

// ---------------------------------------------------------------- images and frames

static const Identity kId = {{0xE6, 0xCA, 0xAB, 0x0D, 0x30, 0x5E, 0xB1, 0x84}, 0x0001, 1};

struct Image {
    uint8_t  bytes[kAppSize]; // padded with 0xFF to whole chunks
    uint32_t size;
    uint16_t chunks;
    uint32_t crc;
};

static Image g_img[2];

static const Image& make_image(uint32_t size, uint32_t seed, int which = 0) {
    Image& im = g_img[which];
    srand(seed);
    im.size = 0;
    for (uint32_t i = 0; i < size; i++) im.bytes[im.size++] = (uint8_t)rand();
    while (im.size % kChunk) im.bytes[im.size++] = 0xFF;
    im.chunks = (uint16_t)(im.size / kChunk);
    im.crc    = crc32(im.bytes, im.size);
    return im;
}

static uint8_t make_frame(uint8_t* f, const Image& im, uint16_t chunk, const Identity& id = kId,
                          uint8_t type = kFirmwareData, uint16_t len_override = 0) {
    uint8_t d[kDataLen];
    memcpy(d, id.vendor_id, 8);
    ddbus::link::put_u16(d + 8, id.product_id);
    d[10] = id.hw_version;
    ddbus::link::put_u16(d + 11, len_override ? len_override : im.chunks);
    ddbus::link::put_u32(d + 13, im.crc);
    ddbus::link::put_u16(d + 17, chunk);
    for (uint8_t i = 0; i < kChunk; i++) {
        uint32_t at = (uint32_t)chunk * kChunk + i;
        d[19 + i]   = at < im.size ? im.bytes[at] : 0xFF;
    }
    return ddbus::link::build(f, kAddrBroadcast, type, d, kDataLen);
}

// Sends one pass in chunk order, losing each frame with probability loss.
// Returns the result of the last accepted frame (kStartApp ends the pass).
static Result send_pass(Loader& l, const Image& im, double loss = 0, int* sent = 0) {
    uint8_t f[64];
    for (uint16_t c = 0; c < im.chunks; c++) {
        if (sent) (*sent)++;
        if (loss > 0 && rand() < loss * RAND_MAX) continue;
        Result r = l.frame(f, make_frame(f, im, c));
        if (r == kStartApp) return r;
    }
    return kAccepted;
}

static bool flash_holds(const Image& im) {
    if (memcmp(g_sim.app, im.bytes, im.size) != 0) return false;
    for (uint32_t i = im.size; i < ((im.size + kPage - 1) / kPage) * kPage; i++)
        if (g_sim.app[i] != 0xFF) return false;
    return true;
}

// ---------------------------------------------------------------- tests

static Loader g_l; // ~1.1 KB, as on the MCU

static void test_crc() {
    const uint8_t s[] = "123456789";
    CHECK_EQ(crc32(s, 9), 0xCBF43926u);
    CHECK_EQ(crc16(s, 9), 0x29B1);
    CHECK_EQ(crc16(s, 9), ddbus::link::crc16(s, 9));
    uint8_t f[64];
    const Image& im = make_image(100, 1);
    uint8_t n  = make_frame(f, im, 0);
    CHECK_EQ(n, kFrameLen);
    CHECK_EQ(ddbus::link::check(f, n), ddbus::link::kOk);
}

static void test_blank_and_one_pass() {
    sim_reset(0xFF);
    CHECK(!app_intact(kFlash));
    sim_reset(0x00);
    CHECK(!app_intact(kFlash));

    const Image& im = make_image(9348, 2); // the 18 W LED driver
    CHECK_EQ(im.chunks, 293);
    g_l.init(&kId, &kFlash, app_intact(kFlash));
    CHECK_EQ(send_pass(g_l, im), kStartApp);
    CHECK_EQ(g_sim.erases, 1);
    CHECK_EQ(g_sim.programs, 74 + 1); // 293 chunks = 73.25 pages, then the record
    CHECK_EQ(g_sim.bad_programs, 0);
    CHECK(flash_holds(im));
    CHECK(app_intact(kFlash));

    // After a restart: the installed image again returns at once, without erasing.
    g_l.init(&kId, &kFlash, app_intact(kFlash));
    uint8_t f[64];
    CHECK_EQ(g_l.frame(f, make_frame(f, im, 100)), kStartApp);
    CHECK_EQ(g_sim.erases, 1);
}

static void test_ignored() {
    sim_reset(0x00);
    const Image& im = make_image(1000, 3);
    g_l.init(&kId, &kFlash, false);
    uint8_t  f[64];
    Identity other = kId;
    other.vendor_id[7] ^= 1;
    CHECK_EQ(g_l.frame(f, make_frame(f, im, 0, other)), kIgnored);
    other = kId;
    other.product_id = 2;
    CHECK_EQ(g_l.frame(f, make_frame(f, im, 0, other)), kIgnored);
    other = kId;
    other.hw_version = 2;
    CHECK_EQ(g_l.frame(f, make_frame(f, im, 0, other)), kIgnored);
    CHECK_EQ(g_l.frame(f, make_frame(f, im, 0, kId, kFirmwareData | 0x40)), kIgnored); // with R
    CHECK_EQ(g_l.frame(f, make_frame(f, im, 0, kId, 0x08)), kIgnored);
    uint8_t n = make_frame(f, im, 0);
    f[20] ^= 1; // CRC-16 no longer matches
    CHECK_EQ(g_l.frame(f, n), kIgnored);
    n = make_frame(f, im, 0);
    f[1] = 0x00; // unicast
    CHECK_EQ(g_l.frame(f, n), kIgnored);
    CHECK_EQ(g_l.frame(f, make_frame(f, im, im.chunks)), kIgnored);                      // past the end
    CHECK_EQ(g_l.frame(f, make_frame(f, im, 0, kId, kFirmwareData, 669)), kIgnored);     // longer than the area
    CHECK_EQ(g_l.frame(f, make_frame(f, im, 0, kId, kFirmwareData, 0xFFFF)), kIgnored);
    CHECK_EQ(g_sim.erases, 0); // nothing above touched the flash
    CHECK_EQ(g_l.frame(f, make_frame(f, im, 0, kId, kFirmwareData, 668)), kAccepted); // fills the area exactly
    CHECK_EQ(g_sim.erases, 1);
}

static void test_lossy_passes() {
    for (uint32_t seed = 1; seed <= 40; seed++) {
        sim_reset(0x5A);
        const Image& im = make_image(5392 + seed * 37, 100 + seed); // around the contact relay's size
        g_l.init(&kId, &kFlash, false);
        srand(seed);
        double loss   = 0.02 + 0.01 * (seed % 20); // 2-21 % of the frames lost
        int    passes = 0, sent = 0;
        Result r      = kAccepted;
        while (r != kStartApp && passes < 30) {
            r = send_pass(g_l, im, loss, &sent);
            passes++;
        }
        CHECK_EQ(r, kStartApp);
        CHECK_EQ(g_sim.erases, 1);
        CHECK_EQ(g_sim.bad_programs, 0);
        CHECK(flash_holds(im));
        CHECK(app_intact(kFlash));
        if (seed == 1 || seed == 20) printf("  %.0f %% loss: %d passes\n", loss * 100, passes);
    }
}

static void test_out_of_order() {
    sim_reset(0x00);
    const Image& im = make_image(4099, 7); // ends mid-page
    g_l.init(&kId, &kFlash, false);
    static uint16_t order[700];
    for (uint16_t c = 0; c < im.chunks; c++) order[c] = c;
    srand(7);
    for (size_t i = im.chunks - 1; i > 0; i--) {
        size_t j = (size_t)rand() % (i + 1);
        uint16_t t = order[i];
        order[i]   = order[j];
        order[j]   = t;
    }
    uint8_t f[64];
    Result  r = kAccepted;
    for (size_t i = 0; i < im.chunks && r != kStartApp; i++) {
        r = g_l.frame(f, make_frame(f, im, order[i]));
        if (i % 3 == 0 && r != kStartApp) r = g_l.frame(f, make_frame(f, im, order[i])); // duplicates
    }
    // Shuffled over 33 pages with 8 slots: pages get evicted, so a second pass is needed.
    if (r != kStartApp) r = send_pass(g_l, im);
    CHECK_EQ(r, kStartApp);
    CHECK_EQ(g_sim.bad_programs, 0);
    CHECK(flash_holds(im));
    CHECK(app_intact(kFlash));
}

static void test_other_image_restarts() {
    sim_reset(0x00);
    const Image& a = make_image(3000, 11, 0);
    const Image& b = make_image(3000, 12, 1);
    g_l.init(&kId, &kFlash, false);
    uint8_t f[64];
    for (uint16_t c = 0; c < 40; c++) g_l.frame(f, make_frame(f, a, c));
    CHECK_EQ(g_sim.erases, 1);
    CHECK_EQ(send_pass(g_l, b), kStartApp); // b starts over
    CHECK_EQ(g_sim.erases, 2);
    CHECK_EQ(g_sim.bad_programs, 0);
    CHECK(flash_holds(b));
    // a is a new image now: the installed b is erased for it.
    g_l.init(&kId, &kFlash, app_intact(kFlash));
    CHECK_EQ(send_pass(g_l, a), kStartApp);
    CHECK_EQ(g_sim.erases, 3);
    CHECK(flash_holds(a));
}

static void test_bad_write_and_restart() {
    sim_reset(0x00);
    const Image& im = make_image(2500, 21);
    g_l.init(&kId, &kFlash, false);
    g_sim.corrupt_next = 1;
    CHECK_EQ(send_pass(g_l, im), kAccepted); // complete, but the CRC-32 does not match
    CHECK(!app_intact(kFlash));
    CHECK_EQ(g_sim.erases, 1);
    CHECK_EQ(send_pass(g_l, im), kStartApp); // erased again and collected again
    CHECK_EQ(g_sim.erases, 2);
    CHECK_EQ(g_sim.bad_programs, 0);
    CHECK(app_intact(kFlash));

    // Interrupted update: power lost after half the image. After the restart
    // the record is erased, so the application is not intact; the image starts over.
    sim_reset(0x00);
    g_l.init(&kId, &kFlash, false);
    uint8_t f[64];
    for (uint16_t c = 0; c < im.chunks / 2; c++) g_l.frame(f, make_frame(f, im, c));
    CHECK(!app_intact(kFlash));
    g_l.init(&kId, &kFlash, app_intact(kFlash));
    CHECK_EQ(send_pass(g_l, im), kStartApp);
    CHECK_EQ(g_sim.erases, 2);
    CHECK_EQ(g_sim.bad_programs, 0);
    CHECK(app_intact(kFlash));

    // A damaged application (one flipped bit) is not intact, and the same image installs again.
    g_sim.app[1234] ^= 4;
    CHECK(!app_intact(kFlash));
    g_l.init(&kId, &kFlash, app_intact(kFlash));
    CHECK_EQ(send_pass(g_l, im), kStartApp);
    CHECK(app_intact(kFlash));
}

int main() {
    test_crc();
    test_blank_and_one_pass();
    test_ignored();
    test_lossy_passes();
    test_out_of_order();
    test_other_image_restarts();
    test_bad_write_and_restart();
    printf("%d checks passed, %d failed\n", g_pass, g_fail);
    return g_fail ? 1 : 0;
}

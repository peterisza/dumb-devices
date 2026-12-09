// ddbus host link: the controller's side of the connection to the host
// (bus-protocol.md, section 10 and Appendix A).
//
// Bytes in from the USB serial port go to rx_bytes(); poll() runs the bus
// lines and turns their events into host messages; tx_take() hands out the
// bytes to send. Messages are COBS-framed with a CRC-16. Main loop only.
#pragma once

#include "controller.h"

#ifndef DDBUS_HOST_TX_SIZE
#define DDBUS_HOST_TX_SIZE 2048
#endif

namespace ddbus {
namespace hostlink {

constexpr uint8_t kMsgMax = 96; // message before encoding (type + fields), without the CRC

// Host -> controller
constexpr uint8_t kBatchMessage  = 0x01;
constexpr uint8_t kBroadcast     = 0x02;
constexpr uint8_t kGetDeviceList = 0x03;
constexpr uint8_t kRescan        = 0x04;
constexpr uint8_t kGetInfo       = 0x05;
constexpr uint8_t kLegacyFrame   = 0x06; // id (2), line (1), legacy frame with its CRC-8
constexpr uint8_t kBroadcastResult = 0x07; // id (2), message type (1), data: "sent" once out on every line
// Controller -> host
constexpr uint8_t kResult         = 0x81;
constexpr uint8_t kBatchDone      = 0x82;
constexpr uint8_t kDeviceMessage  = 0x83;
constexpr uint8_t kDeviceAppeared = 0x84;
constexpr uint8_t kDeviceRestarted = 0x85;
constexpr uint8_t kDeviceMissing  = 0x86;
constexpr uint8_t kLineProblem    = 0x87;
constexpr uint8_t kControllerInfo = 0x88;
constexpr uint8_t kDeviceListDone = 0x89;

constexpr uint8_t kBatchLast = 0x01; // batch message flag

// COBS. encode() returns the encoded length (no trailing 0); out needs
// n + n / 254 + 1 bytes. decode() returns the decoded length, or -1.
uint16_t cobs_encode(const uint8_t* in, uint16_t n, uint8_t* out);
int      cobs_decode(const uint8_t* in, uint16_t n, uint8_t* out, uint16_t max);

// Frames one message: CRC appended, COBS, 0x00. Returns the bytes written to out
// (out needs n + 2 + (n + 2) / 254 + 2 bytes).
uint16_t frame(const uint8_t* msg, uint16_t n, uint8_t* out);

} // namespace hostlink

constexpr uint8_t kHostMaxLines   = 2;
constexpr uint8_t kHostMaxBatches = 8;

struct HostIdentity {
    uint8_t  vendor_id[8];
    uint16_t product_id;
    uint8_t  hw_version;
    uint16_t fw_version;
};

struct HostBatch {
    uint16_t id;
    uint8_t  used;
    uint8_t  closed;      // its last message arrived
    uint8_t  outstanding; // accepted messages without a result yet
};

struct HostStats {
    uint16_t rx_messages, rx_bad_crc, rx_bad;
    uint16_t tx_dropped; // messages lost because the host did not read
    uint16_t tx_stalls;  // the transport could not send for over a second (counted by the firmware)
};

struct Host {
    ControllerLine*     line[kHostMaxLines];
    uint8_t             lines;
    const HostIdentity* ident;
    HostBatch           batch[kHostMaxBatches];
    uint8_t             rx_buf[hostlink::kMsgMax + 8];
    uint8_t             rx_n;
    uint8_t             rx_skip;  // overflowed: drop up to the next 0x00
    uint8_t             tx[DDBUS_HOST_TX_SIZE];
    uint16_t            tx_r, tx_w; // ring; one byte stays free
    uint8_t             list_line, list_addr, list_active; // device list being sent
    // Broadcast with result: one on the lines, one more waiting (firmware data, back to back).
    uint8_t             bres_lines; // lines still sending the current one (0 = none)
    uint16_t            bres_id;
    uint8_t             bnext_used, bnext_type, bnext_len;
    uint16_t            bnext_id;
    uint8_t             bnext_data[link::kMaxData];
    HostStats           stats;

    void init(ControllerLine** lines_, uint8_t n, const HostIdentity* id);

    void     rx_bytes(const uint8_t* d, uint16_t n); // bytes from the host
    void     poll(uint32_t now_ms);                  // runs the lines
    uint16_t tx_take(uint8_t* out, uint16_t max);    // bytes for the host
    uint16_t tx_used() const;

    // internal
    void handle(const uint8_t* m, uint8_t n);
    bool send(const uint8_t* m, uint8_t n);
    void result(uint16_t batch_id, uint8_t index, uint8_t res);
    void batch_done(uint8_t slot);
    void event(uint8_t ln, const CtrlEvent& e);
    void device_list_step();
    bool bcast_start(uint16_t id, uint8_t type, const uint8_t* data, uint8_t len);
    void bcast_answer(uint16_t id, uint8_t res);
    static void sink(void* ctx, uint8_t ln, const CtrlEvent& e);
};

} // namespace ddbus

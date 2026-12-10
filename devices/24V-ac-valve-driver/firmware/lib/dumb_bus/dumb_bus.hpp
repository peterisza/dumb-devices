#pragma once

/*
 * dumb_bus — portable, header-only Dumb Devices bus protocol (C++ subset:
 * no heap, STL, or templates). No hardware code lives here.
 *
 * Frame (LE): [len+64][addr:u32][type:u8][data 0..50][crc16 CCITT-FALSE]
 * EOF = >=EOF_IDLE_MS bus idle. Collision retry backoff 1..16 ms.
 *
 * --- Platform callbacks (Callbacks) ---
 *   transmit(data, len)  Start sending a raw frame; later call on_tx_result(ok).
 *   on_frame(addr, type, data, len)  Delivered for our node_id or broadcast.
 *   now_ms()             Monotonic milliseconds.
 *   random8()            For collision / broadcast jitter.
 *   can_transmit()       false blocks TX (e.g. data-line short to 24V).
 *
 * --- Feed from hardware ---
 *   on_rx_byte(b)        Every received UART byte.
 *   poll()               Call often (~1 ms): detects EOF, runs TX queue.
 *   on_tx_result(ok)     After transmit(): true = done, false = collision→retry.
 *
 * --- Send ---
 *   send(addr, type, data, len)                 Queue a frame (addr usually node_id).
 *   send_delayed_broadcast_response(type,...)   Same, with 1..100 ms random delay.
 *
 * --- Minimal usage ---
 *   DumbBus bus;
 *   Callbacks cb = { transmit_fn, on_frame_fn, now_ms_fn, random8_fn, can_tx_fn };
 *   bus.init(uid32, cb);
 *   // RX IRQ:  bus.on_rx_byte(b);
 *   // TX done: bus.on_tx_result(success);
 *   // loop:    bus.poll();
 *   // app:     bus.send(bus.node_id(), MSG_STATUS, payload, n);
 *
 * Optional: define DUMB_BUS_ENABLE_LIGHTING=1 for legacy lighting TX helpers.
 */

#include <stdint.h>
#include <string.h>

#ifndef DUMB_BUS_ENABLE_LIGHTING
#define DUMB_BUS_ENABLE_LIGHTING 0
#endif

namespace dumb_bus {

enum {
  FRAME_MAX = 64,
  LENGTH_OFFSET = 64,
  ADDR_BROADCAST = 0xFFFFFFFFu,
  CMD_GET_STATUS = 0x00,
  MSG_STATUS = 0x01,
  CMD_RESET = 0x02,
  MSG_DEBUG = 0x03,
  CMD_DEBUG_SWITCH = 0x04,
  EOF_IDLE_MS = 2,
  COLLISION_BACKOFF_MIN_MS = 1,
  COLLISION_BACKOFF_MAX_MS = 16,
  BROADCAST_DELAY_MIN_MS = 1,
  BROADCAST_DELAY_MAX_MS = 100
};

inline uint16_t crc16_ccitt_false(const uint8_t *data, uint8_t len)
{
  uint16_t crc = 0xFFFFu;
  for (uint8_t i = 0; i < len; i++) {
    crc ^= (uint16_t)data[i] << 8;
    for (uint8_t b = 0; b < 8; b++) {
      if (crc & 0x8000u)
        crc = (uint16_t)((crc << 1) ^ 0x1021u);
      else
        crc = (uint16_t)(crc << 1);
    }
  }
  return crc;
}

#if DUMB_BUS_ENABLE_LIGHTING
inline uint8_t crc8_maxim(const uint8_t *data, uint8_t len)
{
  uint8_t crc = 0;
  for (uint8_t i = 0; i < len; i++) {
    crc ^= data[i];
    for (uint8_t b = 0; b < 8; b++) {
      if (crc & 0x01u)
        crc = (uint8_t)((crc >> 1) ^ 0x8Cu);
      else
        crc = (uint8_t)(crc >> 1);
    }
  }
  return crc;
}
#endif

struct Callbacks {
  /* Transmit a raw frame buffer. Must eventually call on_tx_result(). */
  void (*transmit)(const uint8_t *data, uint8_t len);
  /* Valid addressed / broadcast frame for this node. */
  void (*on_frame)(uint32_t addr, uint8_t type, const uint8_t *data, uint8_t data_len);
  uint32_t (*now_ms)(void);
  uint8_t (*random8)(void);
  /* false → do not start TX (e.g. data-line short to 24V). */
  bool (*can_transmit)(void);
};

class DumbBus {
public:
  void init(uint32_t node_id, const Callbacks &cb)
  {
    node_id_ = node_id;
    cb_ = cb;
    rx_len_ = 0;
    rx_overflow_ = false;
    last_rx_ms_ = 0;
    idle_armed_ = false;
    tx_pending_ = false;
    tx_delay_until_ms_ = 0;
    memset(rx_buf_, 0, sizeof(rx_buf_));
    memset(tx_buf_, 0, sizeof(tx_buf_));
  }

  uint32_t node_id() const { return node_id_; }

  void on_rx_byte(uint8_t b)
  {
    last_rx_ms_ = cb_.now_ms ? cb_.now_ms() : 0;
    idle_armed_ = true;
    if (rx_len_ < FRAME_MAX) {
      rx_buf_[rx_len_++] = b;
    } else {
      rx_overflow_ = true;
    }
  }

  /* Call from main loop often enough (e.g. every 1 ms). */
  void poll()
  {
    const uint32_t now = cb_.now_ms ? cb_.now_ms() : 0;

    if (idle_armed_ && rx_len_ > 0) {
      if ((now - last_rx_ms_) >= EOF_IDLE_MS) {
        finish_rx_frame();
        idle_armed_ = false;
      }
    }

    if (tx_pending_ && !tx_in_flight_) {
      if ((int32_t)(now - tx_delay_until_ms_) >= 0) {
        if (cb_.can_transmit && !cb_.can_transmit()) {
          /* Stay pending; retry later with small delay. */
          tx_delay_until_ms_ = now + COLLISION_BACKOFF_MIN_MS;
          return;
        }
        tx_in_flight_ = true;
        if (cb_.transmit)
          cb_.transmit(tx_buf_, tx_len_);
      }
    }
  }

  /* Platform finished a transmit attempt. */
  void on_tx_result(bool success)
  {
    tx_in_flight_ = false;
    if (success) {
      tx_pending_ = false;
      return;
    }
    /* Collision: random backoff 1..16 ms, then retry same frame. */
    uint8_t r = cb_.random8 ? cb_.random8() : 1;
    uint8_t backoff = (uint8_t)(COLLISION_BACKOFF_MIN_MS +
                                (r % (COLLISION_BACKOFF_MAX_MS - COLLISION_BACKOFF_MIN_MS + 1)));
    tx_delay_until_ms_ = (cb_.now_ms ? cb_.now_ms() : 0) + backoff;
    tx_pending_ = true;
  }

  bool send(uint32_t addr, uint8_t type, const uint8_t *data, uint8_t data_len)
  {
    if (data_len > 50)
      return false;
    /* Never clobber an in-flight bitbang — caller should retry via dirty flag. */
    if (tx_in_flight_)
      return false;
    const uint8_t frame_len = (uint8_t)(1 + 4 + 1 + data_len + 2);
    if (frame_len > FRAME_MAX)
      return false;

    tx_buf_[0] = (uint8_t)(frame_len + LENGTH_OFFSET);
    tx_buf_[1] = (uint8_t)(addr);
    tx_buf_[2] = (uint8_t)(addr >> 8);
    tx_buf_[3] = (uint8_t)(addr >> 16);
    tx_buf_[4] = (uint8_t)(addr >> 24);
    tx_buf_[5] = type;
    if (data_len && data)
      memcpy(&tx_buf_[6], data, data_len);
    const uint16_t crc = crc16_ccitt_false(tx_buf_, (uint8_t)(frame_len - 2));
    tx_buf_[frame_len - 2] = (uint8_t)(crc);
    tx_buf_[frame_len - 1] = (uint8_t)(crc >> 8);
    tx_len_ = frame_len;
    tx_pending_ = true;
    tx_in_flight_ = false;
    tx_delay_until_ms_ = cb_.now_ms ? cb_.now_ms() : 0;
    return true;
  }

  /* Queue send after a random 1..100 ms (broadcast response). */
  bool send_delayed_broadcast_response(uint8_t type, const uint8_t *data, uint8_t data_len)
  {
    if (!send(node_id_, type, data, data_len))
      return false;
    uint8_t r = cb_.random8 ? cb_.random8() : 1;
    uint8_t d = (uint8_t)(BROADCAST_DELAY_MIN_MS +
                          (r % (BROADCAST_DELAY_MAX_MS - BROADCAST_DELAY_MIN_MS + 1)));
    tx_delay_until_ms_ = (cb_.now_ms ? cb_.now_ms() : 0) + d;
    return true;
  }

  bool busy() const { return tx_pending_ || tx_in_flight_; }

#if DUMB_BUS_ENABLE_LIGHTING
  bool send_lighting(uint8_t num_lights, const uint8_t *rgbw_pairs, uint16_t fade_ms, uint8_t brightness)
  {
    if (num_lights == 0 || num_lights > 29)
      return false;
    const uint8_t body = (uint8_t)(1 + num_lights * 2 + 2 + 1);
    const uint8_t total = (uint8_t)(body + 1);
    if (total > FRAME_MAX)
      return false;
    tx_buf_[0] = num_lights;
    memcpy(&tx_buf_[1], rgbw_pairs, (size_t)num_lights * 2);
    const uint8_t off = (uint8_t)(1 + num_lights * 2);
    tx_buf_[off] = (uint8_t)fade_ms;
    tx_buf_[off + 1] = (uint8_t)(fade_ms >> 8);
    tx_buf_[off + 2] = brightness;
    tx_buf_[off + 3] = crc8_maxim(tx_buf_, (uint8_t)(total - 1));
    tx_len_ = total;
    tx_pending_ = true;
    tx_in_flight_ = false;
    tx_delay_until_ms_ = cb_.now_ms ? cb_.now_ms() : 0;
    return true;
  }
#endif

private:
  void finish_rx_frame()
  {
    const uint8_t n = rx_len_;
    const bool overflow = rx_overflow_;
    rx_len_ = 0;
    rx_overflow_ = false;

    if (n == 0 || overflow)
      return;

    /* Legacy lighting / noise: first byte < 64 — ignore. */
    if (rx_buf_[0] < LENGTH_OFFSET)
      return;

    /* Length mismatch. */
    if (n < 8 || (uint8_t)(rx_buf_[0] - LENGTH_OFFSET) != n)
      return;

    const uint16_t got = (uint16_t)rx_buf_[n - 2] | ((uint16_t)rx_buf_[n - 1] << 8);
    const uint16_t expect = crc16_ccitt_false(rx_buf_, (uint8_t)(n - 2));
    if (got != expect)
      return;

    const uint32_t addr = (uint32_t)rx_buf_[1] |
                          ((uint32_t)rx_buf_[2] << 8) |
                          ((uint32_t)rx_buf_[3] << 16) |
                          ((uint32_t)rx_buf_[4] << 24);
    if (addr != node_id_ && addr != ADDR_BROADCAST)
      return;

    const uint8_t type = rx_buf_[5];
    const uint8_t data_len = (uint8_t)(n - 8);
    if (cb_.on_frame)
      cb_.on_frame(addr, type, &rx_buf_[6], data_len);
  }

  uint32_t node_id_;
  Callbacks cb_;
  uint8_t rx_buf_[FRAME_MAX];
  uint8_t rx_len_;
  bool rx_overflow_;
  uint32_t last_rx_ms_;
  bool idle_armed_;

  uint8_t tx_buf_[FRAME_MAX];
  uint8_t tx_len_;
  bool tx_pending_;
  bool tx_in_flight_;
  uint32_t tx_delay_until_ms_;
};

} /* namespace dumb_bus */

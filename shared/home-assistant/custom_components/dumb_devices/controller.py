"""Connection to one Dumb Devices bus controller over its USB serial port.

Plain asyncio, no Home Assistant imports. It owns the port: only one program
may read it, or messages are split between the readers.

Commands of one Home Assistant action (a scene, an area, a group, "all on")
go out as one batch, so the controller can group them into shared frames: the
batch stays open while commands of the same action keep coming (5 ms after
the last one, at most 25 ms after the first). Several commands for one device
in a batch are merged where the product allows it (both outputs of an LED
driver into one "channels" command, both contacts of a contact relay into one
"set"), since the controller sends a device its next message only after the
reply to the previous one.
"""

from __future__ import annotations

import asyncio
import logging
import os
import termios
from collections.abc import Callable
from dataclasses import dataclass, field

from . import protocol as p

_LOGGER = logging.getLogger(__name__)

BATCH_QUIET = 0.005  # s: a batch is sent this long after its last command
BATCH_MAX_WAIT = 0.025  # s: ... but at most this long after its first
BATCH_MAX = 32       # messages per batch (one bus line holds 32 requests)
RESULT_TIMEOUT = 15  # s until a command without a result counts as lost
BUSY_RETRIES = 5
BUSY_DELAY = 0.3     # s


@dataclass
class Device:
    device_id: bytes
    line: int
    advert: p.Advertisement | None
    present: bool = True


@dataclass
class Result:
    code: int            # p.RES_*
    mtype: int | None = None
    data: bytes = b""

    @property
    def ok(self) -> bool:
        return self.code in (p.RES_REPLY, p.RES_SENT)


@dataclass
class _Command:
    device_id: bytes
    mtype: int
    data: bytes
    future: asyncio.Future
    tries: int = 0
    legacy: bool = False  # a legacy frame: never sent again as a batch message


@dataclass
class _Batch:
    commands: list[_Command] = field(default_factory=list)


def _open_port(path: str) -> int:
    fd = os.open(path, os.O_RDWR | os.O_NOCTTY | os.O_NONBLOCK)
    try:
        attrs = termios.tcgetattr(fd)
        attrs[0] = 0  # iflag: raw
        attrs[1] = 0  # oflag: raw
        attrs[2] = termios.CS8 | termios.CREAD | termios.CLOCAL
        attrs[3] = 0  # lflag: no echo, no canonical mode
        attrs[4] = attrs[5] = termios.B115200  # ignored by CDC
        termios.tcsetattr(fd, termios.TCSANOW, attrs)
        termios.tcflush(fd, termios.TCIOFLUSH)
    except OSError:
        os.close(fd)
        raise
    return fd


class Controller:
    """Events reach on_event(kind, *args):
    ("message", device_id, mtype, data), ("appeared", Device), ("restarted", device_id),
    ("missing", device_id), ("line", line, problem), ("disconnected",)."""

    def __init__(self, path: str, on_event: Callable[..., None] | None = None) -> None:
        self.path = path
        self.on_event = on_event or (lambda *a: None)
        self.devices: dict[bytes, Device] = {}
        self.info: p.ControllerInfo | None = None
        self.line_problems: dict[int, int] = {}
        self._fd: int | None = None
        self._loop: asyncio.AbstractEventLoop | None = None
        self._deframer = p.Deframer()
        self._tx = bytearray()
        self._queue: list[_Command] = []
        self._flush_handle: asyncio.TimerHandle | None = None
        self._batch_first = 0.0
        self._batch_group: object = None
        self._batches: dict[int, _Batch] = {}
        self._next_batch = 1
        self._info_waiters: list[asyncio.Future] = []
        self._probing = False
        self._list_waiters: list[asyncio.Future] = []

    @property
    def connected(self) -> bool:
        return self._fd is not None

    async def connect(self) -> None:
        self._loop = asyncio.get_running_loop()
        self._fd = await self._loop.run_in_executor(None, _open_port, self.path)
        self._loop.add_reader(self._fd, self._readable)

    def close(self) -> None:
        if self._fd is None:
            return
        loop = self._loop
        assert loop is not None
        loop.remove_reader(self._fd)
        loop.remove_writer(self._fd)
        try:
            os.close(self._fd)
        except OSError:
            pass
        self._fd = None
        self._tx.clear()
        if self._flush_handle:
            self._flush_handle.cancel()
            self._flush_handle = None
        for cmd in self._queue:
            if not cmd.future.done():
                cmd.future.set_exception(ConnectionError("controller disconnected"))
        self._queue.clear()
        for batch in self._batches.values():
            for cmd in batch.commands:
                if cmd and not cmd.future.done():
                    cmd.future.set_exception(ConnectionError("controller disconnected"))
        self._batches.clear()
        for w in self._info_waiters + self._list_waiters:
            if not w.done():
                w.set_exception(ConnectionError("controller disconnected"))
        self._info_waiters.clear()
        self._list_waiters.clear()

    # ------------------------------------------------------------ requests

    async def get_info(self, timeout: float = 3) -> p.ControllerInfo:
        fut = self._loop.create_future()
        self._info_waiters.append(fut)
        self._send([p.GET_INFO])
        return await asyncio.wait_for(fut, timeout)

    async def get_device_list(self, timeout: float = 5) -> dict[bytes, Device]:
        """Every device the controller has assigned; also refreshes self.devices."""
        fut = self._loop.create_future()
        self._list_waiters.append(fut)
        self._send([p.GET_DEVICE_LIST])
        await asyncio.wait_for(fut, timeout)
        return self.devices

    def rescan(self) -> None:
        self._send([p.RESCAN])

    def command(self, device_id: bytes, mtype: int, data: bytes = b"", group: object = None) -> asyncio.Future:
        """Queues one message for a device; the future gets its Result. group
        identifies the action it belongs to (Home Assistant's context ID):
        while commands of the same group keep coming, the batch waits for them."""
        fut = self._loop.create_future()
        if not self.connected:
            fut.set_exception(ConnectionError("controller not connected"))
            return fut
        self._queue.append(_Command(bytes(device_id), mtype, bytes(data), fut))
        now = self._loop.time()
        if self._flush_handle is None:
            self._batch_first = now
            self._batch_group = group
            self._flush_handle = self._loop.call_later(BATCH_QUIET, self._flush)
        elif group is not None and group == self._batch_group:
            self._flush_handle.cancel()
            at = min(now + BATCH_QUIET, self._batch_first + BATCH_MAX_WAIT)
            self._flush_handle = self._loop.call_at(at, self._flush)
        return fut

    def legacy(self, line: int, frame: bytes) -> asyncio.Future:
        """Sends a legacy lighting frame on a line (0 or 1); the future gets its Result
        (RES_SENT once it went out)."""
        fut = self._loop.create_future()
        if not self.connected:
            fut.set_exception(ConnectionError("controller not connected"))
            return fut
        bid = self._next_batch
        self._next_batch = (self._next_batch + 1) & 0xFFFF or 1
        self._batches[bid] = _Batch([_Command(b"", 0, b"", fut, legacy=True)])
        self._send(bytes([p.LEGACY_FRAME]) + bid.to_bytes(2, "little") + bytes([line]) + frame)
        self._loop.call_later(RESULT_TIMEOUT, self._expire, bid)
        return fut

    # ------------------------------------------------------------ sending

    def _merge(self, cmds: list[_Command]) -> list[_Command]:
        """Merges the commands for one device where its product allows it."""
        by_dev: dict[bytes, list[_Command]] = {}
        for c in cmds:
            by_dev.setdefault(c.device_id, []).append(c)
        out: list[_Command] = []
        done: set[bytes] = set()
        for c in cmds:
            if c.device_id in done:
                continue
            group = by_dev[c.device_id]
            dev = self.devices.get(c.device_id)
            product = dev.advert.product if dev and dev.advert else None
            merged = p.merge_commands(product, [(x.mtype, x.data) for x in group]) if len(group) > 1 else None
            if merged is None:
                out.append(c)
                continue
            done.add(c.device_id)
            mtype, data = merged
            fut = self._loop.create_future()

            def pass_on(f: asyncio.Future, originals=[x.future for x in group]) -> None:
                for o in originals:
                    if o.done():
                        continue
                    if f.exception():
                        o.set_exception(f.exception())
                    else:
                        o.set_result(f.result())

            fut.add_done_callback(pass_on)
            out.append(_Command(c.device_id, mtype, data, fut))
        return out

    def _flush(self) -> None:
        self._flush_handle = None
        n_in = len(self._queue)
        self._queue = self._merge(self._queue)
        if n_in:
            _LOGGER.debug(
                "batch after %.1f ms: %d commands, %d after merging: %s",
                (self._loop.time() - self._batch_first) * 1000,
                n_in,
                len(self._queue),
                ", ".join(f"{c.device_id.hex()[:6]}:0x{c.mtype:02x}" for c in self._queue),
            )
        while self._queue and self.connected:
            cmds, self._queue = self._queue[:BATCH_MAX], self._queue[BATCH_MAX:]
            bid = self._next_batch
            self._next_batch = (self._next_batch + 1) & 0xFFFF or 1
            self._batches[bid] = _Batch(cmds)
            for i, c in enumerate(cmds):
                self._send(p.batch_message(bid, i, i == len(cmds) - 1, c.device_id, c.mtype, c.data))
            self._loop.call_later(RESULT_TIMEOUT, self._expire, bid)

    def _expire(self, bid: int) -> None:
        batch = self._batches.pop(bid, None)
        if not batch:
            return
        for c in batch.commands:
            if c and not c.future.done():
                c.future.set_result(Result(p.RES_NO_REPLY))
        _LOGGER.warning("batch %d: no result from the controller", bid)
        # Is the controller still talking at all? Its USB sending has been seen
        # to stop (after shorts on a lamp output) until the port was reopened.
        if self.connected and not self._probing:
            self._probing = True
            self._loop.create_task(self._probe())

    async def _probe(self) -> None:
        try:
            await self.get_info(timeout=3)
            _LOGGER.info("controller %s answers; the bus was slow or a device did not reply", self.path)
        except (TimeoutError, ConnectionError):
            if self.connected:
                self._lost("it sends nothing back: reopening the port")
        finally:
            self._probing = False

    def _send(self, msg) -> None:
        if self._fd is None:
            return
        self._tx += p.frame(bytes(msg))
        self._write()

    def _write(self) -> None:
        if self._fd is None:
            return
        try:
            while self._tx:
                n = os.write(self._fd, self._tx)
                del self._tx[:n]
        except BlockingIOError:
            self._loop.add_writer(self._fd, self._writable)
            return
        except OSError as err:
            self._lost(err)
            return

    def _writable(self) -> None:
        self._loop.remove_writer(self._fd)
        self._write()

    # ------------------------------------------------------------ receiving

    def _readable(self) -> None:
        try:
            data = os.read(self._fd, 4096)
        except BlockingIOError:
            return
        except OSError as err:
            self._lost(err)
            return
        if not data:
            self._lost(None)
            return
        for m in self._deframer.feed(data):
            try:
                self._handle(m)
            except Exception:  # a bad message must not stop the reader
                _LOGGER.exception("message %s", m.hex(" "))

    def _lost(self, err) -> None:
        _LOGGER.warning("controller %s lost: %s", self.path, err)
        self.close()
        self.on_event("disconnected")

    def _handle(self, m: bytes) -> None:
        t = m[0]
        if t == p.RESULT and len(m) >= 5:
            bid, index, code = int.from_bytes(m[1:3], "little"), m[3], m[4]
            batch = self._batches.get(bid)
            if not batch or index >= len(batch.commands) or batch.commands[index] is None:
                return
            cmd = batch.commands[index]
            if code == p.RES_BUSY and cmd.tries < BUSY_RETRIES and not cmd.legacy:
                cmd.tries += 1
                self._loop.call_later(BUSY_DELAY, self._requeue, cmd)
            elif not cmd.future.done():
                cmd.future.set_result(Result(code, m[5] if len(m) > 5 else None, bytes(m[6:])))
            if code == p.RES_REPLY and len(m) > 5 and m[5] & ~p.R_FLAG == p.TYPE_STATUS:
                self.on_event("reply", cmd.device_id, bytes(m[6:]))
            batch.commands[index] = None
        elif t == p.BATCH_DONE and len(m) >= 3:
            self._batches.pop(int.from_bytes(m[1:3], "little"), None)
        elif t == p.DEVICE_MESSAGE and len(m) >= 10:
            self.on_event("message", bytes(m[1:9]), m[9], bytes(m[10:]))
        elif t == p.DEVICE_APPEARED and len(m) >= 10:
            dev = Device(bytes(m[1:9]), m[9], p.parse_advertisement(m[10:]))
            self.devices[dev.device_id] = dev
            self.on_event("appeared", dev)
        elif t == p.DEVICE_RESTARTED and len(m) >= 9:
            self.on_event("restarted", bytes(m[1:9]))
        elif t == p.DEVICE_MISSING and len(m) >= 9:
            dev = self.devices.get(bytes(m[1:9]))
            if dev:
                dev.present = False
            self.on_event("missing", bytes(m[1:9]))
        elif t == p.LINE_PROBLEM and len(m) >= 3:
            self.line_problems[m[1]] = m[2]
            self.on_event("line", m[1], m[2])
        elif t == p.CONTROLLER_INFO:
            self.info = p.parse_controller_info(m)
            for w in self._info_waiters:
                if not w.done():
                    w.set_result(self.info)
            self._info_waiters.clear()
        elif t == p.DEVICE_LIST_DONE:
            for w in self._list_waiters:
                if not w.done():
                    w.set_result(None)
            self._list_waiters.clear()

    def _requeue(self, cmd: _Command) -> None:
        if cmd.future.done():
            return
        if not self.connected:
            cmd.future.set_exception(ConnectionError("controller disconnected"))
            return
        self._queue.append(cmd)
        if self._flush_handle is None:
            self._flush_handle = self._loop.call_later(BATCH_QUIET, self._flush)

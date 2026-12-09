"""Legacy garden lights (bus-protocol.md, section 12).

They only receive, and one frame sets every light on a line at once, so this
keeps the values of all of them per line and sends the whole table whenever
one changes. Changes within 10 ms go out as one frame. No Home Assistant imports.
"""

from __future__ import annotations

import asyncio

from . import protocol as p
from .controller import Controller, Result

COLLECT = 0.01  # s


class LegacyLines:
    def __init__(self, controller: Controller) -> None:
        self.controller = controller
        self.values: dict[int, dict[int, tuple[int, int, int, int]]] = {0: {}, 1: {}}
        self._pending: dict[int, tuple[int, list[asyncio.Future]]] = {}
        self._handles: dict[int, asyncio.TimerHandle] = {}

    def register(self, line: int, light_id: int) -> None:
        """A light the frame must include (dark until set)."""
        self.values[line].setdefault(light_id, (0, 0, 0, 0))

    def preset(self, line: int, light_id: int, rgbw: tuple[int, int, int, int]) -> None:
        """Sets a light's value without sending (restoring state before the first frame)."""
        self.values[line][light_id] = rgbw

    def set(self, line: int, light_id: int, rgbw: tuple[int, int, int, int], fade_ms: int) -> asyncio.Future:
        """Sets one light; the future gets the Result of the frame that carries it."""
        self.values[line][light_id] = rgbw
        loop = asyncio.get_running_loop()
        fut = loop.create_future()
        fade, waiters = self._pending.get(line, (0, []))
        self._pending[line] = (max(fade, fade_ms), [*waiters, fut])
        if line not in self._handles:
            self._handles[line] = loop.call_later(COLLECT, self._send, line)
        return fut

    def _send(self, line: int) -> None:
        self._handles.pop(line, None)
        fade, waiters = self._pending.pop(line, (0, []))
        vals = self.values[line]
        lights = [vals.get(i, (0, 0, 0, 0)) for i in range(max(vals) + 1)] if vals else []
        if not lights:
            for w in waiters:
                w.set_result(Result(p.RES_SENT))
            return
        res = self.controller.legacy(line, p.legacy_frame(lights[: p.LEGACY_MAX_LIGHTS], 255, fade))

        def done(f: asyncio.Future) -> None:
            for w in waiters:
                if w.done():
                    continue
                if f.exception():
                    w.set_exception(f.exception())
                else:
                    w.set_result(f.result())

        res.add_done_callback(done)

    def close(self) -> None:
        for h in self._handles.values():
            h.cancel()
        self._handles.clear()
        for _, waiters in self._pending.values():
            for w in waiters:
                if not w.done():
                    w.set_exception(ConnectionError("closed"))
        self._pending.clear()

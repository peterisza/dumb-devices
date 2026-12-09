"""Contact relay: each contact as a switch.

A closed contact needs a refresh within its timeout (the device opens it
otherwise), so while a switch is on, the integration sends the command again
every third of the timeout. If Home Assistant or the bus controller stops,
the contact opens by itself. Pulses and sequences are actions on these
switches (dumb_devices.pulse, dumb_devices.sequence).
"""

from __future__ import annotations

from datetime import timedelta
import logging
from typing import Any

from homeassistant.components.switch import SwitchEntity
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.dispatcher import async_dispatcher_connect
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback
from homeassistant.helpers.event import async_track_time_interval

from . import DumbDevicesConfigEntry, Hub
from . import protocol as p
from .const import CONF_CONTACT_TIMEOUT, DEFAULT_CONTACT_TIMEOUT
from .controller import Device
from .entity import BusEntity

_LOGGER = logging.getLogger(__name__)

ACTIVITY = {0: "idle", 1: "pulse", 2: "sequence"}


async def async_setup_entry(
    hass: HomeAssistant, entry: DumbDevicesConfigEntry, async_add_entities: AddConfigEntryEntitiesCallback
) -> None:
    hub = entry.runtime_data
    known: set[bytes] = set()

    @callback
    def add(dev: Device) -> None:
        if dev.device_id in known or not dev.advert or dev.advert.product != p.PRODUCT_CONTACT_RELAY:
            return
        known.add(dev.device_id)
        async_add_entities([ContactSwitch(hub, dev, 0), ContactSwitch(hub, dev, 1)])

    for dev in list(hub.controller.devices.values()):
        add(dev)
    entry.async_on_unload(async_dispatcher_connect(hass, hub.signal("new_device"), add))


class ContactSwitch(BusEntity, SwitchEntity):
    """Contact 1 (K1) or contact 2 (K2): on = closed."""

    def __init__(self, hub: Hub, dev: Device, contact: int) -> None:
        super().__init__(hub, dev)
        self._contact = contact
        self._attr_unique_id = f"{dev.device_id.hex()}_contact{contact + 1}"
        self._attr_name = f"Contact {contact + 1}"
        self._timeout = int(hub.entry.options.get(CONF_CONTACT_TIMEOUT, DEFAULT_CONTACT_TIMEOUT))
        self._wanted = False  # Home Assistant keeps it closed (refreshing)
        self._unsub_refresh = None
        self._first_status = True
        self._timeouts: int | None = None
        self._attr_is_on = None

    async def async_will_remove_from_hass(self) -> None:
        self._stop_refresh()

    def _apply(self, data: bytes) -> bool:
        st = p.parse_relay_status(data)
        if st is None:
            return False
        closed = bool(st.contacts & (1 << self._contact))
        if self._first_status:
            # Closed and held (no pulse running) when Home Assistant starts: it
            # was closed by us before a restart, so keep refreshing it.
            self._first_status = False
            if closed and st.activity == 0 and not self._wanted:
                self._wanted = True
                self._start_refresh()
        elif self._wanted and not closed and st.activity == 0 and st.timeouts != self._timeouts:
            _LOGGER.warning("%s opened by its refresh timeout: refreshes did not arrive", self.entity_id)
            self._wanted = False
            self._stop_refresh()
        self._timeouts = st.timeouts
        self._attr_is_on = closed
        self._attr_extra_state_attributes = {
            "activity": ACTIVITY.get(st.activity, st.activity),
            "refresh_timeouts": st.timeouts,
            "error_code": f"0x{st.error:02x}",
        }
        return True

    async def async_turn_on(self, **kwargs: Any) -> None:
        await self._command(p.RELAY_SET, p.relay_set(self._contact, True, self._timeout))
        self._wanted = True
        self._start_refresh()

    async def async_turn_off(self, **kwargs: Any) -> None:
        self._wanted = False
        self._stop_refresh()
        await self._command(p.RELAY_SET, p.relay_set(self._contact, False, self._timeout))

    def _start_refresh(self) -> None:
        if self._unsub_refresh is None:
            self._unsub_refresh = async_track_time_interval(
                self.hass, self._refresh_closed, timedelta(seconds=max(1, self._timeout / 3))
            )

    def _stop_refresh(self) -> None:
        if self._unsub_refresh is not None:
            self._unsub_refresh()
            self._unsub_refresh = None

    async def _refresh_closed(self, _now) -> None:
        if not self._wanted:
            return
        try:
            await self._command(p.RELAY_SET, p.relay_set(self._contact, True, self._timeout))
        except Exception as err:  # noqa: BLE001 - the next refresh tries again
            _LOGGER.warning("%s: refresh failed: %s", self.entity_id, err)

    # Actions (registered in __init__.py)

    async def async_pulse(self, duration: float) -> None:
        """Closes this contact for `duration` seconds, then opens it."""
        self._wanted = False
        self._stop_refresh()
        await self._command(p.RELAY_PULSE, p.relay_pulse(self._contact, round(duration * 1000)))

    async def async_sequence(self, before: float, pulse: float, after: float) -> None:
        """Closes this contact, waits, pulses the other one, waits, opens this one."""
        self._wanted = False
        self._stop_refresh()
        await self._command(
            p.RELAY_SEQUENCE,
            p.relay_sequence(self._contact, round(before * 1000), round(pulse * 1000), round(after * 1000)),
        )

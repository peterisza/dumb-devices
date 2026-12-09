"""Buttons: per contact relay a pulse button per contact (gate openers, door buzzers,
push-button inputs) and the advanced pulse buttons; per device on the bus a Reset button."""

from __future__ import annotations

from homeassistant.components.button import ButtonDeviceClass, ButtonEntity
from homeassistant.const import EntityCategory
from homeassistant.core import HomeAssistant, callback
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers.dispatcher import async_dispatcher_connect
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from . import DumbDevicesConfigEntry, Hub
from . import protocol as p
from .const import (
    CONF_PULSE_LENGTH,
    CONF_SEQ_AFTER,
    CONF_SEQ_BEFORE,
    CONF_SEQ_PULSE,
    DEFAULT_PULSE_LENGTH,
    DEFAULT_SEQ,
)
from .controller import Device
from .entity import BusEntity


async def async_setup_entry(
    hass: HomeAssistant, entry: DumbDevicesConfigEntry, async_add_entities: AddConfigEntryEntitiesCallback
) -> None:
    hub = entry.runtime_data
    known: set[bytes] = set()

    @callback
    def add(dev: Device) -> None:
        if dev.device_id in known or not dev.advert:
            return
        known.add(dev.device_id)
        async_add_entities([ResetButton(hub, dev)])
        if dev.advert.product != p.PRODUCT_CONTACT_RELAY:
            return
        async_add_entities(
            [
                PulseButton(hub, dev, 0),
                PulseButton(hub, dev, 1),
                AdvancedPulseButton(hub, dev, 0),
                AdvancedPulseButton(hub, dev, 1),
            ]
        )

    for dev in list(hub.controller.devices.values()):
        add(dev)
    entry.async_on_unload(async_dispatcher_connect(hass, hub.signal("new_device"), add))


class PulseButton(BusEntity, ButtonEntity):
    """Closes contact 1 or 2 for the pulse length from the options, then opens it."""

    def __init__(self, hub: Hub, dev: Device, contact: int) -> None:
        super().__init__(hub, dev)
        self._contact = contact
        self._attr_unique_id = f"{dev.device_id.hex()}_pulse{contact + 1}"
        self._attr_name = f"Pulse contact {contact + 1}"
        self._length_ms = round(float(hub.entry.options.get(CONF_PULSE_LENGTH, DEFAULT_PULSE_LENGTH)) * 1000)

    async def _refresh(self) -> None:
        return  # no state of its own; the switches show the contacts

    async def async_press(self) -> None:
        await self._command(p.RELAY_PULSE, p.relay_pulse(self._contact, self._length_ms))


class AdvancedPulseButton(BusEntity, ButtonEntity):
    """The sequence with the times from the options, starting with contact 1
    or contact 2: that one closes, after "before" the other contact pulses,
    after "after" the first one opens."""

    def __init__(self, hub: Hub, dev: Device, first: int) -> None:
        super().__init__(hub, dev)
        self._first = first
        a, b = first + 1, 2 - first
        self._attr_unique_id = f"{dev.device_id.hex()}_advanced_pulse{a}"
        self._attr_name = f"Advanced pulse {a} \u2192 {b}"
        o = {k: hub.entry.options.get(k, d) for k, d in DEFAULT_SEQ.items()}
        self._times = [round(float(o[k]) * 1000) for k in (CONF_SEQ_BEFORE, CONF_SEQ_PULSE, CONF_SEQ_AFTER)]

    async def _refresh(self) -> None:
        return

    async def async_press(self) -> None:
        await self._command(p.RELAY_SEQUENCE, p.relay_sequence(self._first, *self._times))


class ResetButton(BusEntity, ButtonEntity):
    """Restarts the device (command 0x04): clears a latched fault. The outputs
    start off, as after any restart."""

    _attr_name = "Reset"
    _attr_device_class = ButtonDeviceClass.RESTART
    _attr_entity_category = EntityCategory.DIAGNOSTIC

    def __init__(self, hub: Hub, dev: Device) -> None:
        super().__init__(hub, dev)
        self._attr_unique_id = f"{dev.device_id.hex()}_reset"

    async def _refresh(self) -> None:
        return

    async def async_press(self) -> None:
        try:
            r = await self._hub.controller.command(self._id, p.TYPE_RESET)
        except ConnectionError as err:
            raise HomeAssistantError(f"bus controller not connected: {err}") from err
        if r.code != p.RES_SENT:
            raise HomeAssistantError(f"{self.entity_id}: {p.RESULT_NAMES.get(r.code, r.code)}")

"""Lights: the 18 W and 8 W LED drivers, and legacy garden lights.

18 W: either one tunable-white lamp (brightness and colour temperature,
commands 0x80/0x82) or, for drivers listed in the options, two separate
dimmable lamps on its two outputs (command 0x83, one output each).
8 W: one dimmable lamp (command 0x80: brightness, fade).
"""

from __future__ import annotations

import logging
from typing import Any

from homeassistant.components.light import (
    ATTR_BRIGHTNESS,
    ATTR_COLOR_TEMP_KELVIN,
    ATTR_RGBW_COLOR,
    ATTR_TRANSITION,
    ColorMode,
    LightEntity,
    LightEntityFeature,
)
from homeassistant.core import HomeAssistant, callback
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.dispatcher import async_dispatcher_connect
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback
from homeassistant.helpers.restore_state import RestoreEntity

from . import DumbDevicesConfigEntry, Hub
from . import protocol as p
from .const import (
    COLD_KELVIN,
    CONF_BRIGHTNESS_MODE,
    CONF_DEFAULT_TRANSITION,
    CONF_LIGHT_ID,
    CONF_LINE,
    CONF_SPLIT_OUTPUTS,
    DEFAULT_TRANSITION,
    DOMAIN,
    MODE_RELATIVE,
    SUBENTRY_LEGACY,
    WARM_KELVIN,
)
from .controller import Device

_LOGGER = logging.getLogger(__name__)


async def async_setup_entry(
    hass: HomeAssistant, entry: DumbDevicesConfigEntry, async_add_entities: AddConfigEntryEntitiesCallback
) -> None:
    hub = entry.runtime_data
    split = set(entry.options.get(CONF_SPLIT_OUTPUTS, []))
    known: set[bytes] = set()

    @callback
    def add(dev: Device) -> None:
        if dev.device_id in known or not dev.advert:
            return
        if dev.advert.product == p.PRODUCT_LED_DRIVER_8W:
            known.add(dev.device_id)
            async_add_entities([DimmerLight(hub, dev)])
            return
        if dev.advert.product != p.PRODUCT_LED_DRIVER:
            return
        known.add(dev.device_id)
        idhex = dev.device_id.hex()
        if idhex in split:
            entities: list[LightEntity] = [OutputLight(hub, dev, 0), OutputLight(hub, dev, 1)]
        else:
            entities = [DriverLight(hub, dev)]
        # Lights of the other layout are gone for good: remove them from the registry.
        wanted = {e.unique_id for e in entities}
        reg = er.async_get(hass)
        for ent in er.async_entries_for_config_entry(reg, entry.entry_id):
            if ent.domain == "light" and ent.unique_id.split("_")[0] == idhex and ent.unique_id not in wanted:
                reg.async_remove(ent.entity_id)
        async_add_entities(entities)

    for dev in list(hub.controller.devices.values()):
        add(dev)
    entry.async_on_unload(async_dispatcher_connect(hass, hub.signal("new_device"), add))

    # Legacy garden lights: one entry each, added by hand under the controller.
    for sub in entry.get_subentries_of_type(SUBENTRY_LEGACY):
        async_add_entities([LegacyLight(hub, sub)], config_subentry_id=sub.subentry_id)


class _DriverEntity(LightEntity):
    """What both layouts share: device, availability, status updates, sending."""

    _attr_has_entity_name = True
    _attr_should_poll = False
    _attr_supported_features = LightEntityFeature.TRANSITION

    def __init__(self, hub: Hub, dev: Device) -> None:
        self._hub = hub
        self._id = dev.device_id
        idhex = dev.device_id.hex()
        a = dev.advert
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, idhex)},
            manufacturer="Dumb Devices",
            model=a.name,
            name=a.name,
            serial_number=idhex,
            sw_version=str(a.fw),
            hw_version=str(a.hw),
            via_device_id=hub.controller_device_id,
        )
        self._default_transition = float(hub.entry.options.get(CONF_DEFAULT_TRANSITION, DEFAULT_TRANSITION))
        self._attr_is_on = None  # unknown until the first status

    @property
    def available(self) -> bool:
        return self._hub.available and self._hub.device_present(self._id)

    async def async_added_to_hass(self) -> None:
        self.async_on_remove(async_dispatcher_connect(self.hass, self._hub.signal("available"), self._changed))
        self.async_on_remove(async_dispatcher_connect(self.hass, self._hub.signal("device"), self._device))
        self.async_on_remove(async_dispatcher_connect(self.hass, self._hub.signal("status"), self._status))
        self.hass.async_create_task(self._refresh())

    @callback
    def _changed(self) -> None:
        self.async_write_ha_state()
        if self.available:
            self.hass.async_create_task(self._refresh())

    @callback
    def _device(self, device_id: bytes) -> None:
        if device_id == self._id:
            self._changed()

    @callback
    def _status(self, device_id: bytes, data: bytes) -> None:
        if device_id == self._id and self._apply(data):
            self.async_write_ha_state()

    async def _refresh(self) -> None:
        try:
            r = await self._hub.controller.command(self._id, p.TYPE_STATUS | p.R_FLAG)
        except ConnectionError:
            return
        if r.code == p.RES_REPLY and self._apply(r.data):
            self.async_write_ha_state()

    def _apply(self, data: bytes) -> bool:
        st = p.parse_driver_status(data)
        if st is None:
            return False
        self._apply_status(st)
        self._attr_extra_state_attributes = {"error_code": f"0x{st.error:02x}"}
        return True

    def _apply_status(self, st: p.DriverStatus) -> None:
        raise NotImplementedError

    def _fade(self, transition: float | None) -> int:
        if transition is None:  # dashboard sliders and toggles send none
            transition = self._default_transition
        return max(0, min(255, round(float(transition) * 10)))

    async def _send(self, mtype: int, data: bytes) -> None:
        try:
            # One Home Assistant action (scene, area, group) = one batch.
            group = self._context.id if self._context else None
            r = await self._hub.controller.command(self._id, mtype | p.R_FLAG, data, group)
        except ConnectionError as err:
            raise HomeAssistantError(f"bus controller not connected: {err}") from err
        if r.code != p.RES_REPLY:
            raise HomeAssistantError(f"{self.entity_id}: {p.RESULT_NAMES.get(r.code, r.code)}")
        self._apply(r.data)
        self.async_write_ha_state()


class DriverLight(_DriverEntity):
    """One tunable-white lamp on both outputs."""

    _attr_name = None
    _attr_supported_color_modes = {ColorMode.COLOR_TEMP}
    _attr_color_mode = ColorMode.COLOR_TEMP
    _attr_min_color_temp_kelvin = WARM_KELVIN
    _attr_max_color_temp_kelvin = COLD_KELVIN

    def __init__(self, hub: Hub, dev: Device) -> None:
        super().__init__(hub, dev)
        self._attr_unique_id = dev.device_id.hex()
        relative = hub.entry.options.get(CONF_BRIGHTNESS_MODE) == MODE_RELATIVE
        self._command = p.CMD_RELATIVE if relative else p.CMD_LIGHT
        self._brightness = 0
        self._mix = 128
        self._last_on = 255
        self._attr_color_temp_kelvin = p.mix_to_kelvin(self._mix, WARM_KELVIN, COLD_KELVIN)

    def _apply_status(self, st: p.DriverStatus) -> None:
        if st.command == p.CMD_CHANNELS:  # set per output: shown as the nearest brightness and mix
            b = max(st.a, st.b)
            mix = round(255 * st.a / (st.a + st.b)) if st.a + st.b else self._mix
        else:
            b, mix = st.a, st.b
        self._brightness, self._mix = b, mix
        if b:
            self._last_on = b
        self._attr_is_on = b > 0
        self._attr_brightness = b if b else None
        self._attr_color_temp_kelvin = p.mix_to_kelvin(mix, WARM_KELVIN, COLD_KELVIN)

    async def async_turn_on(self, **kwargs: Any) -> None:
        b = int(kwargs.get(ATTR_BRIGHTNESS, self._brightness or self._last_on))
        mix = self._mix
        if ATTR_COLOR_TEMP_KELVIN in kwargs:
            mix = p.kelvin_to_mix(int(kwargs[ATTR_COLOR_TEMP_KELVIN]), WARM_KELVIN, COLD_KELVIN)
        b = max(1, min(255, b))
        await self._send(self._command, bytes([b, mix, self._fade(kwargs.get(ATTR_TRANSITION))]))

    async def async_turn_off(self, **kwargs: Any) -> None:
        await self._send(self._command, bytes([0, self._mix, self._fade(kwargs.get(ATTR_TRANSITION))]))


class OutputLight(_DriverEntity):
    """One of two separate dimmable lamps: output 1 (OUT1) or output 2 (OUT2)."""

    _attr_supported_color_modes = {ColorMode.BRIGHTNESS}
    _attr_color_mode = ColorMode.BRIGHTNESS

    def __init__(self, hub: Hub, dev: Device, output: int) -> None:
        super().__init__(hub, dev)
        self._output = output
        self._attr_unique_id = f"{dev.device_id.hex()}_{output + 1}"
        self._attr_name = f"Output {output + 1}"
        self._level = 0
        self._last_on = 255

    def _apply_status(self, st: p.DriverStatus) -> None:
        if st.command == p.CMD_CHANNELS:
            v = st.a if self._output == 0 else st.b
        elif st.command == p.CMD_RELATIVE:  # set as one lamp: roughly this output's share
            share = min(1, st.b / 128) if self._output == 0 else min(1, (255 - st.b) / 127)
            v = round(st.a * share)
        else:
            v = round(st.a * (st.b if self._output == 0 else 255 - st.b) / 255)
        self._level = v
        if v:
            self._last_on = v
        self._attr_is_on = v > 0
        self._attr_brightness = v if v else None

    async def async_turn_on(self, **kwargs: Any) -> None:
        v = max(1, min(255, int(kwargs.get(ATTR_BRIGHTNESS, self._level or self._last_on))))
        await self._send(p.CMD_OUTPUT, bytes([self._output, v, self._fade(kwargs.get(ATTR_TRANSITION))]))

    async def async_turn_off(self, **kwargs: Any) -> None:
        await self._send(p.CMD_OUTPUT, bytes([self._output, 0, self._fade(kwargs.get(ATTR_TRANSITION))]))


class DimmerLight(_DriverEntity):
    """The 8 W LED driver: one dimmable lamp."""

    _attr_name = None
    _attr_supported_color_modes = {ColorMode.BRIGHTNESS}
    _attr_color_mode = ColorMode.BRIGHTNESS

    def __init__(self, hub: Hub, dev: Device) -> None:
        super().__init__(hub, dev)
        self._attr_unique_id = dev.device_id.hex()
        self._level = 0
        self._last_on = 255

    def _apply(self, data: bytes) -> bool:
        st = p.parse_dimmer_status(data)
        if st is None:
            return False
        self._level = st.brightness
        if st.brightness:
            self._last_on = st.brightness
        self._attr_is_on = st.brightness > 0
        self._attr_brightness = st.brightness if st.brightness else None
        self._attr_extra_state_attributes = {"error_code": f"0x{st.error:02x}"}
        return True

    async def async_turn_on(self, **kwargs: Any) -> None:
        v = max(1, min(255, int(kwargs.get(ATTR_BRIGHTNESS, self._level or self._last_on))))
        await self._send(p.CMD_LEVEL, bytes([v, self._fade(kwargs.get(ATTR_TRANSITION))]))

    async def async_turn_off(self, **kwargs: Any) -> None:
        await self._send(p.CMD_LEVEL, bytes([0, self._fade(kwargs.get(ATTR_TRANSITION))]))


class LegacyLight(LightEntity, RestoreEntity):
    """A legacy garden light (bus-protocol.md, section 12): RGBW, 16 steps per colour.

    It only receives, so its state is what was last sent (restored after a
    restart, and sent again then). Brightness scales its colour values; the
    frame's own brightness stays at full."""

    _attr_has_entity_name = True
    _attr_name = None
    _attr_should_poll = False
    _attr_assumed_state = True
    _attr_supported_color_modes = {ColorMode.RGBW}
    _attr_color_mode = ColorMode.RGBW
    _attr_supported_features = LightEntityFeature.TRANSITION

    def __init__(self, hub: Hub, sub) -> None:
        self._hub = hub
        self._line = int(sub.data[CONF_LINE]) - 1
        self._light_id = int(sub.data[CONF_LIGHT_ID])
        self._attr_unique_id = f"legacy_{sub.subentry_id}"
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, f"legacy_{sub.subentry_id}")},
            manufacturer="Dumb Devices",
            model=f"Legacy garden light (line {self._line + 1}, ID {self._light_id})",
            name=sub.title,
            via_device_id=hub.controller_device_id,
        )
        self._default_transition = float(hub.entry.options.get(CONF_DEFAULT_TRANSITION, DEFAULT_TRANSITION))
        self._rgbw: tuple[int, int, int, int] = (0, 0, 0, 255)
        self._attr_brightness = 255
        self._attr_is_on = False
        self._attr_rgbw_color = self._rgbw
        hub.legacy.register(self._line, self._light_id)

    @property
    def available(self) -> bool:
        return self._hub.available

    async def async_added_to_hass(self) -> None:
        self.async_on_remove(
            async_dispatcher_connect(self.hass, self._hub.signal("available"), self.async_write_ha_state)
        )
        last = await self.async_get_last_state()
        if last is not None:
            self._attr_is_on = last.state == "on"
            if (rgbw := last.attributes.get(ATTR_RGBW_COLOR)) and len(rgbw) == 4:
                self._rgbw = tuple(int(c) for c in rgbw)
            if (b := last.attributes.get(ATTR_BRIGHTNESS)) is not None:
                self._attr_brightness = int(b)
        self._attr_rgbw_color = self._rgbw
        # The lights start dark after a power-up: send what Home Assistant shows.
        self.hass.async_create_task(self._send(0, raise_errors=False))

    def _nibbles(self) -> tuple[int, int, int, int]:
        if not self._attr_is_on:
            return (0, 0, 0, 0)
        scale = (self._attr_brightness or 255) / 255
        n = [round(c / 255 * scale * 15) for c in self._rgbw]
        if not any(n):  # on, but below one step: the strongest colour at its lowest step
            n[max(range(4), key=lambda i: self._rgbw[i])] = 1
        return tuple(n)

    async def async_turn_on(self, **kwargs: Any) -> None:
        if ATTR_RGBW_COLOR in kwargs:
            self._rgbw = tuple(int(c) for c in kwargs[ATTR_RGBW_COLOR])
        if ATTR_BRIGHTNESS in kwargs:
            self._attr_brightness = int(kwargs[ATTR_BRIGHTNESS])
        self._attr_is_on = True
        self._attr_rgbw_color = self._rgbw
        await self._send(self._fade_ms(kwargs.get(ATTR_TRANSITION)))

    async def async_turn_off(self, **kwargs: Any) -> None:
        self._attr_is_on = False
        await self._send(self._fade_ms(kwargs.get(ATTR_TRANSITION)))

    def _fade_ms(self, transition: float | None) -> int:
        if transition is None:
            transition = self._default_transition
        return max(0, min(p.LEGACY_MAX_FADE_MS, round(float(transition) * 1000)))

    async def _send(self, fade_ms: int, raise_errors: bool = True) -> None:
        self.async_write_ha_state()
        try:
            r = await self._hub.legacy.set(self._line, self._light_id, self._nibbles(), fade_ms)
        except ConnectionError as err:
            if raise_errors:
                raise HomeAssistantError(f"bus controller not connected: {err}") from err
            return
        if r.code != p.RES_SENT and raise_errors:
            raise HomeAssistantError(f"{self.entity_id}: {p.RESULT_NAMES.get(r.code, r.code)}")

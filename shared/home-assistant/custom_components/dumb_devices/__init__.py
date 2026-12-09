"""Dumb Devices: bus controller on USB, with the devices behind it."""

from __future__ import annotations

import logging
from collections.abc import Callable

import voluptuous as vol

from homeassistant.config_entries import ConfigEntry
from homeassistant.const import Platform
from homeassistant.core import HomeAssistant, callback
from homeassistant.exceptions import ConfigEntryNotReady
from homeassistant.helpers import config_validation as cv
from homeassistant.helpers import device_registry as dr
from homeassistant.helpers import issue_registry as ir
from homeassistant.helpers import service
from homeassistant.helpers.dispatcher import async_dispatcher_send
from homeassistant.helpers.event import async_call_later

from . import protocol as p
from .const import CONF_PORT, DOMAIN, LATCH_SECONDS, RECONNECT_DELAY
from .controller import Controller, Device
from .legacy import LegacyLines

_LOGGER = logging.getLogger(__name__)

PLATFORMS = [Platform.LIGHT, Platform.SWITCH, Platform.BUTTON, Platform.BINARY_SENSOR, Platform.SENSOR]

CONFIG_SCHEMA = cv.config_entry_only_config_schema(DOMAIN)

_SECONDS = vol.All(vol.Coerce(float), vol.Range(min=0, max=p.RELAY_MAX_MS / 1000))


async def async_setup(hass: HomeAssistant, config: dict) -> bool:
    # Contact relay actions on its switches: a pulse of any length, the sequence.
    service.async_register_platform_entity_service(
        hass,
        DOMAIN,
        "pulse",
        entity_domain=Platform.SWITCH,
        schema={vol.Required("duration"): vol.All(_SECONDS, vol.Range(min=0.001))},
        func="async_pulse",
    )
    service.async_register_platform_entity_service(
        hass,
        DOMAIN,
        "sequence",
        entity_domain=Platform.SWITCH,
        schema={
            vol.Required("before"): _SECONDS,
            vol.Required("pulse"): _SECONDS,
            vol.Required("after"): _SECONDS,
        },
        func="async_sequence",
    )
    return True

type DumbDevicesConfigEntry = ConfigEntry[Hub]


class Hub:
    """One controller and the Home Assistant side of its events.

    Signals (see signal()): "available" (connection changed), "new_device"
    (Device), "device" (device_id: present, missing or restarted),
    "status" (device_id, status data), "error" (device_id: its error code
    changed; errors holds it, from every status the controller passes on)."""

    def __init__(self, hass: HomeAssistant, entry: ConfigEntry) -> None:
        self.hass = hass
        self.entry = entry
        self.controller = Controller(entry.data[CONF_PORT], self._event)
        self.legacy = LegacyLines(self.controller)
        self.controller_device_id: str | None = None
        self._reconnect_unsub = None
        self._stopping = False
        self.errors: dict[bytes, int] = {}
        self.latched: set[bytes] = set()  # a latching code that stayed: outputs off until a reset
        self._latch_checks: dict[bytes, Callable[[], None]] = {}

    def _note_status(self, device_id: bytes, data: bytes) -> None:
        """Every status: number, error code, ... The error code is kept per device."""
        if len(data) < 2:
            return
        code, old = data[1], self.errors.get(device_id)
        if code == old:
            return
        self.errors[device_id] = code
        if device_id in self.latched:
            self.latched.discard(device_id)
            ir.async_delete_issue(self.hass, DOMAIN, self._issue_id(device_id))
        if cancel := self._latch_checks.pop(device_id, None):
            cancel()
        if code and not old:
            _LOGGER.warning("%s: %s (error code 0x%02x)", self._who(device_id), p.error_text(code), code)
        elif not code and old:
            _LOGGER.info("%s: fault cleared", self._who(device_id))
        if code & 0x7F in p.LATCHING and not code & 0x80:
            # A retry reports this code for a second, then clears it or trips again.
            # callback(): runs in the event loop (a plain function would run in a worker thread)
            self._latch_checks[device_id] = async_call_later(
                self.hass, LATCH_SECONDS, callback(lambda _now, d=device_id: self._latch_check(d))
            )
        async_dispatcher_send(self.hass, self.signal("error"), device_id)

    @staticmethod
    def _issue_id(device_id: bytes) -> str:
        return f"latched_{device_id.hex()}"

    def device_name(self, device_id: bytes) -> str:
        """The name shown in Home Assistant (the user's, if they renamed the device)."""
        d = dr.async_get(self.hass).async_get_device(identifiers={(DOMAIN, device_id.hex())})
        if d:
            return d.name_by_user or d.name or device_id.hex()
        dev = self.controller.devices.get(device_id)
        return dev.advert.name if dev and dev.advert else device_id.hex()

    def _who(self, device_id: bytes) -> str:
        dev = self.controller.devices.get(device_id)
        return f"{dev.advert.name if dev and dev.advert else 'device'} {device_id.hex()[:6]}"

    @callback
    def _latch_check(self, device_id: bytes) -> None:
        self._latch_checks.pop(device_id, None)
        code = self.errors.get(device_id, 0)
        if code & 0x7F in p.LATCHING and not code & 0x80:
            self.latched.add(device_id)
            _LOGGER.warning(
                "%s: %s: outputs off until the device is reset", self._who(device_id), p.error_text(code, True)
            )
            ir.async_create_issue(
                self.hass,
                DOMAIN,
                self._issue_id(device_id),
                is_fixable=True,
                severity=ir.IssueSeverity.ERROR,
                translation_key="latched",
                translation_placeholders={
                    "name": self.device_name(device_id),
                    "error": p.error_text(code, True),
                },
                data={"entry_id": self.entry.entry_id, "device_id": device_id.hex()},
            )
            async_dispatcher_send(self.hass, self.signal("error"), device_id)

    @property
    def available(self) -> bool:
        return self.controller.connected

    def signal(self, name: str) -> str:
        return f"{DOMAIN}_{self.entry.entry_id}_{name}"

    def device_present(self, device_id: bytes) -> bool:
        dev = self.controller.devices.get(device_id)
        return bool(dev and dev.present)

    async def async_start(self) -> None:
        await self.controller.connect()
        try:
            await self._sync()
        except Exception:
            self.controller.close()
            raise

    async def _sync(self) -> None:
        info = await self.controller.get_info()
        if info.tx_dropped or info.tx_stalls:
            _LOGGER.warning(
                "bus controller since its start: %d messages dropped, %d USB send stalls",
                info.tx_dropped,
                info.tx_stalls,
            )
        reg = dr.async_get(self.hass)
        dev = reg.async_get_or_create(
            config_entry_id=self.entry.entry_id,
            identifiers={(DOMAIN, f"controller:{self.entry.data[CONF_PORT]}")},
            manufacturer="Dumb Devices",
            model="Bus controller",
            name="Bus controller",
            sw_version=str(info.fw),
            hw_version=str(info.hw),
        )
        self.controller_device_id = dev.id
        await self.controller.get_device_list()
        async_dispatcher_send(self.hass, self.signal("available"))

    def stop(self) -> None:
        self._stopping = True
        for device_id in self.latched:  # raised again from the first status after a reload
            ir.async_delete_issue(self.hass, DOMAIN, self._issue_id(device_id))
        self.latched.clear()
        for cancel in self._latch_checks.values():
            cancel()
        self._latch_checks.clear()
        self.legacy.close()
        if self._reconnect_unsub:
            self._reconnect_unsub()
            self._reconnect_unsub = None
        self.controller.close()

    @callback
    def _event(self, kind: str, *args) -> None:
        if kind == "disconnected":
            async_dispatcher_send(self.hass, self.signal("available"))
            self._schedule_reconnect()
        elif kind == "appeared":
            dev: Device = args[0]
            if dev.advert and dev.device_id not in self.errors:
                self.errors[dev.device_id] = dev.advert.error  # until its first status
            async_dispatcher_send(self.hass, self.signal("new_device"), dev)
            async_dispatcher_send(self.hass, self.signal("device"), dev.device_id)
        elif kind in ("missing", "restarted"):
            async_dispatcher_send(self.hass, self.signal("device"), args[0])
        elif kind == "message":
            device_id, mtype, data = args
            if mtype & ~p.R_FLAG == p.TYPE_STATUS:
                self._note_status(device_id, data)
                async_dispatcher_send(self.hass, self.signal("status"), device_id, data)
        elif kind == "reply":
            self._note_status(*args)
        elif kind == "line":
            line, problem = args
            text = p.PROBLEMS.get(problem, str(problem))
            if problem:
                _LOGGER.warning("bus line %d: %s", line + 1, text)
            else:
                _LOGGER.info("bus line %d: ok again", line + 1)

    def _schedule_reconnect(self) -> None:
        if self._stopping or self._reconnect_unsub:
            return
        self._reconnect_unsub = async_call_later(self.hass, RECONNECT_DELAY, self._reconnect)

    async def _reconnect(self, _now) -> None:
        self._reconnect_unsub = None
        if self._stopping:
            return
        try:
            await self.controller.connect()
            await self._sync()
        except (OSError, TimeoutError, ConnectionError) as err:
            _LOGGER.debug("reconnect to %s failed: %s", self.controller.path, err)
            self.controller.close()
            self._schedule_reconnect()
        else:
            _LOGGER.info("bus controller %s connected again", self.controller.path)


async def async_setup_entry(hass: HomeAssistant, entry: DumbDevicesConfigEntry) -> bool:
    hub = Hub(hass, entry)
    try:
        await hub.async_start()
    except (OSError, TimeoutError, ConnectionError) as err:
        hub.stop()
        raise ConfigEntryNotReady(f"bus controller on {entry.data[CONF_PORT]}: {err}") from err
    entry.runtime_data = hub
    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    entry.async_on_unload(entry.add_update_listener(_options_updated))
    return True


async def _options_updated(hass: HomeAssistant, entry: DumbDevicesConfigEntry) -> None:
    await hass.config_entries.async_reload(entry.entry_id)


async def async_unload_entry(hass: HomeAssistant, entry: DumbDevicesConfigEntry) -> bool:
    ok = await hass.config_entries.async_unload_platforms(entry, PLATFORMS)
    if ok:
        entry.runtime_data.stop()
    return ok

"""Base for the entities of devices on the bus (the contact relay's switches and buttons)."""

from __future__ import annotations

from homeassistant.core import callback
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.dispatcher import async_dispatcher_connect
from homeassistant.helpers.entity import Entity

from . import Hub
from . import protocol as p
from .const import DOMAIN
from .controller import Device, Result


def bus_device_info(hub: Hub, dev: Device) -> DeviceInfo:
    idhex = dev.device_id.hex()
    a = dev.advert
    return DeviceInfo(
        identifiers={(DOMAIN, idhex)},
        manufacturer="Dumb Devices",
        model=a.name,
        name=a.name,
        serial_number=idhex,
        sw_version=str(a.fw),
        hw_version=str(a.hw),
        via_device_id=hub.controller_device_id,
    )


class BusEntity(Entity):
    """Availability, status updates and commands for one device on the bus."""

    _attr_has_entity_name = True
    _attr_should_poll = False

    def __init__(self, hub: Hub, dev: Device) -> None:
        self._hub = hub
        self._id = dev.device_id
        self._attr_device_info = bus_device_info(hub, dev)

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
        """New status data; True if the entity state changed. Override."""
        return False

    async def _command(self, mtype: int, data: bytes) -> Result:
        """Sends a command with R; applies the status in the reply."""
        try:
            # One Home Assistant action (scene, area, group) = one batch.
            group = self._context.id if self._context else None
            r = await self._hub.controller.command(self._id, mtype | p.R_FLAG, data, group)
        except ConnectionError as err:
            raise HomeAssistantError(f"bus controller not connected: {err}") from err
        if r.code != p.RES_REPLY:
            raise HomeAssistantError(f"{self.entity_id}: {p.RESULT_NAMES.get(r.code, r.code)}")
        if self._apply(r.data):
            self.async_write_ha_state()
        return r

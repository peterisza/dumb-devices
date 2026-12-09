"""An "Error" diagnostic sensor per device on the bus: the error code in words."""

from __future__ import annotations

from homeassistant.components.sensor import SensorEntity
from homeassistant.const import EntityCategory
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.dispatcher import async_dispatcher_connect
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from . import DumbDevicesConfigEntry, Hub
from . import protocol as p
from .binary_sensor import ErrorEntity
from .controller import Device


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
        async_add_entities([ErrorSensor(hub, dev)])

    for dev in list(hub.controller.devices.values()):
        add(dev)
    entry.async_on_unload(async_dispatcher_connect(hass, hub.signal("new_device"), add))


class ErrorSensor(ErrorEntity, SensorEntity):
    _attr_name = "Error"
    _attr_entity_category = EntityCategory.DIAGNOSTIC
    _attr_icon = "mdi:alert-circle-outline"

    def __init__(self, hub: Hub, dev: Device) -> None:
        super().__init__(hub, dev)
        self._attr_unique_id = f"{dev.device_id.hex()}_error"

    async def _refresh(self) -> None:
        return  # the Problem sensor and the device's other entities ask for the status

    @property
    def native_value(self) -> str:
        return p.error_text(self._code, self._latched)

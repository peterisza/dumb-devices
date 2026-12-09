"""A "Problem" sensor per device on the bus: on while the device reports an error.

Diagnostic, like "Error": it shows on the device page and can be used in
automations, but stays off the automatic dashboard. A latched fault also
raises a Repairs issue with a "Reset now" fix (__init__.py, repairs.py)."""

from __future__ import annotations

from homeassistant.components.binary_sensor import BinarySensorDeviceClass, BinarySensorEntity
from homeassistant.const import EntityCategory
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.dispatcher import async_dispatcher_connect
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from . import DumbDevicesConfigEntry, Hub
from . import protocol as p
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
        async_add_entities([ProblemSensor(hub, dev)])

    for dev in list(hub.controller.devices.values()):
        add(dev)
    entry.async_on_unload(async_dispatcher_connect(hass, hub.signal("new_device"), add))


class ErrorEntity(BusEntity):
    """Follows the device's error code as the hub keeps it."""

    def __init__(self, hub: Hub, dev: Device) -> None:
        super().__init__(hub, dev)

    @property
    def _code(self) -> int:
        return self._hub.errors.get(self._id, 0)

    async def async_added_to_hass(self) -> None:
        await super().async_added_to_hass()
        self.async_on_remove(async_dispatcher_connect(self.hass, self._hub.signal("error"), self._error))

    @callback
    def _error(self, device_id: bytes) -> None:
        if device_id == self._id:
            self.async_write_ha_state()

    @property
    def extra_state_attributes(self) -> dict:
        return {"error_code": f"0x{self._code:02x}", "error": p.error_text(self._code, self._latched)}

    @property
    def _latched(self) -> bool:
        return self._id in self._hub.latched


class ProblemSensor(ErrorEntity, BinarySensorEntity):
    _attr_device_class = BinarySensorDeviceClass.PROBLEM
    _attr_name = "Problem"
    _attr_entity_category = EntityCategory.DIAGNOSTIC

    def __init__(self, hub: Hub, dev: Device) -> None:
        super().__init__(hub, dev)
        self._attr_unique_id = f"{dev.device_id.hex()}_problem"

    @property
    def is_on(self) -> bool:
        return self._code != 0

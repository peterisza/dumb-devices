"""Repairs: a latched fault (raised in __init__.py) is fixed by resetting the device."""

from __future__ import annotations

from homeassistant.components.repairs import ConfirmRepairFlow, RepairsFlow, RepairsFlowResult
from homeassistant.core import HomeAssistant

from . import protocol as p
from .const import DOMAIN


class ResetFlow(ConfirmRepairFlow):
    """Confirm, then send the reset command (0x04). The device restarts and
    its next status clears the fault, which removes the issue."""

    def __init__(self, entry_id: str, device_id: str) -> None:
        super().__init__()
        self._entry_id = entry_id
        self._device_id = bytes.fromhex(device_id)

    async def async_step_confirm(self, user_input: dict[str, str] | None = None) -> RepairsFlowResult:
        if user_input is None:
            return await super().async_step_confirm()
        entry = self.hass.config_entries.async_get_entry(self._entry_id)
        hub = getattr(entry, "runtime_data", None) if entry else None
        if hub is None:
            return self.async_abort(reason="not_sent")
        try:
            r = await hub.controller.command(self._device_id, p.TYPE_RESET)
        except ConnectionError:
            return self.async_abort(reason="not_sent")
        if r.code != p.RES_SENT:
            return self.async_abort(reason="not_sent")
        return self.async_create_entry(data={})


async def async_create_fix_flow(
    hass: HomeAssistant, issue_id: str, data: dict[str, str | int | float | None] | None
) -> RepairsFlow:
    data = data or {}
    return ResetFlow(str(data.get("entry_id", "")), str(data.get("device_id", "")))

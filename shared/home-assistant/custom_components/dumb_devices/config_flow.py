"""Set-up: choose the controller's serial port; options: brightness mode."""

from __future__ import annotations

from typing import Any

import voluptuous as vol

from homeassistant.config_entries import (
    ConfigEntry,
    ConfigFlow,
    ConfigFlowResult,
    ConfigSubentryFlow,
    OptionsFlow,
    SubentryFlowResult,
)
from homeassistant.const import CONF_NAME
from homeassistant.core import callback
from homeassistant.helpers.selector import (
    NumberSelector,
    NumberSelectorConfig,
    NumberSelectorMode,
    SelectOptionDict,
    SelectSelector,
    SelectSelectorConfig,
    SelectSelectorMode,
)

from .const import (
    CONF_BRIGHTNESS_MODE,
    CONF_CONTACT_TIMEOUT,
    CONF_DEFAULT_TRANSITION,
    CONF_PULSE_LENGTH,
    CONF_SEQ_AFTER,
    CONF_SEQ_BEFORE,
    CONF_SEQ_PULSE,
    DEFAULT_CONTACT_TIMEOUT,
    DEFAULT_SEQ,
    DEFAULT_PULSE_LENGTH,
    CONF_LIGHT_ID,
    CONF_LINE,
    CONF_PORT,
    CONF_SPLIT_OUTPUTS,
    DEFAULT_TRANSITION,
    DOMAIN,
    MODE_CONSTANT,
    MODE_RELATIVE,
    SUBENTRY_LEGACY,
    USB_PID,
    USB_VID,
)
from . import protocol as p
from .controller import Controller


def _list_ports() -> list[tuple[str, str, bool]]:
    """(path, label, is a bus controller), bus controllers first."""
    import serial.tools.list_ports  # noqa: PLC0415 - blocking, runs in the executor

    out = []
    for port in serial.tools.list_ports.comports():
        ours = port.vid == USB_VID and port.pid == USB_PID
        label = f"{port.device} - {port.description}" if port.description not in (None, "n/a") else port.device
        out.append((port.device, label, ours))
    out.sort(key=lambda x: not x[2])
    return out


async def _probe(path: str) -> None:
    c = Controller(path)
    await c.connect()
    try:
        await c.get_info()
    finally:
        c.close()


class DumbDevicesConfigFlow(ConfigFlow, domain=DOMAIN):
    VERSION = 1

    async def async_step_user(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        errors: dict[str, str] = {}
        if user_input is not None:
            path = user_input[CONF_PORT]
            await self.async_set_unique_id(path)
            self._abort_if_unique_id_configured()
            try:
                await _probe(path)
            except (OSError, TimeoutError, ConnectionError):
                errors["base"] = "cannot_connect"
            else:
                return self.async_create_entry(title=f"Bus controller ({path})", data={CONF_PORT: path})

        ports = await self.hass.async_add_executor_job(_list_ports)
        default = ports[0][0] if ports else ""
        schema = vol.Schema(
            {
                vol.Required(CONF_PORT, default=default): SelectSelector(
                    SelectSelectorConfig(
                        options=[SelectOptionDict(value=path, label=label) for path, label, _ in ports],
                        custom_value=True,
                        mode=SelectSelectorMode.DROPDOWN,
                    )
                )
            }
        )
        return self.async_show_form(step_id="user", data_schema=schema, errors=errors)

    @staticmethod
    @callback
    def async_get_options_flow(config_entry: ConfigEntry) -> OptionsFlow:
        return DumbDevicesOptionsFlow()

    @classmethod
    @callback
    def async_get_supported_subentry_types(cls, config_entry: ConfigEntry) -> dict[str, type[ConfigSubentryFlow]]:
        return {SUBENTRY_LEGACY: LegacyLightFlow}


class LegacyLightFlow(ConfigSubentryFlow):
    """Adds or edits a legacy garden light: name, bus line, light ID."""

    async def async_step_user(self, user_input: dict[str, Any] | None = None) -> SubentryFlowResult:
        return await self._form("user", user_input, None)

    async def async_step_reconfigure(self, user_input: dict[str, Any] | None = None) -> SubentryFlowResult:
        return await self._form("reconfigure", user_input, self._get_reconfigure_subentry())

    async def _form(self, step: str, user_input: dict[str, Any] | None, sub) -> SubentryFlowResult:
        errors: dict[str, str] = {}
        if user_input is not None:
            line, light_id = int(user_input[CONF_LINE]), int(user_input[CONF_LIGHT_ID])
            for other in self._get_entry().get_subentries_of_type(SUBENTRY_LEGACY):
                if (sub is None or other.subentry_id != sub.subentry_id) and (
                    int(other.data[CONF_LINE]),
                    int(other.data[CONF_LIGHT_ID]),
                ) == (line, light_id):
                    errors[CONF_LIGHT_ID] = "id_in_use"
            if not errors:
                data = {CONF_LINE: line, CONF_LIGHT_ID: light_id}
                if sub is None:
                    return self.async_create_entry(title=user_input[CONF_NAME], data=data)
                return self.async_update_and_abort(self._get_entry(), sub, title=user_input[CONF_NAME], data=data)
        current = user_input or (
            {CONF_NAME: sub.title, CONF_LINE: str(sub.data[CONF_LINE]), CONF_LIGHT_ID: sub.data[CONF_LIGHT_ID]}
            if sub
            else {CONF_NAME: "Garden light", CONF_LINE: "1", CONF_LIGHT_ID: 0}
        )
        schema = vol.Schema(
            {
                vol.Required(CONF_NAME): str,
                vol.Required(CONF_LINE): SelectSelector(
                    SelectSelectorConfig(options=["1", "2"], mode=SelectSelectorMode.LIST)
                ),
                vol.Required(CONF_LIGHT_ID): NumberSelector(
                    NumberSelectorConfig(min=0, max=28, step=1, mode=NumberSelectorMode.BOX)
                ),
            }
        )
        return self.async_show_form(
            step_id=step,
            data_schema=self.add_suggested_values_to_schema(schema, {**current, CONF_LINE: str(current[CONF_LINE])}),
            errors=errors,
        )


class DumbDevicesOptionsFlow(OptionsFlow):
    async def async_step_init(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        if user_input is not None:
            return self.async_create_entry(data=user_input)
        opts = self.config_entry.options
        # Drivers that run two separate lamps: the ones the controller knows,
        # plus any chosen before that are not connected now.
        split = list(opts.get(CONF_SPLIT_OUTPUTS, []))
        drivers: dict[str, str] = {}
        hub = getattr(self.config_entry, "runtime_data", None)
        if hub is not None:
            for dev in hub.controller.devices.values():
                if dev.advert and dev.advert.product == p.PRODUCT_LED_DRIVER:
                    idhex = dev.device_id.hex()
                    drivers[idhex] = f"{dev.advert.name} ({idhex})"
        for idhex in split:
            drivers.setdefault(idhex, idhex)
        schema = vol.Schema(
            {
                vol.Required(
                    CONF_BRIGHTNESS_MODE, default=opts.get(CONF_BRIGHTNESS_MODE, MODE_CONSTANT)
                ): SelectSelector(
                    SelectSelectorConfig(
                        options=[MODE_CONSTANT, MODE_RELATIVE],
                        translation_key=CONF_BRIGHTNESS_MODE,
                        mode=SelectSelectorMode.LIST,
                    )
                ),
                vol.Required(
                    CONF_DEFAULT_TRANSITION, default=opts.get(CONF_DEFAULT_TRANSITION, DEFAULT_TRANSITION)
                ): NumberSelector(
                    NumberSelectorConfig(
                        min=0, max=25.5, step=0.1, unit_of_measurement="s", mode=NumberSelectorMode.BOX
                    )
                ),
                vol.Required(
                    CONF_CONTACT_TIMEOUT, default=opts.get(CONF_CONTACT_TIMEOUT, DEFAULT_CONTACT_TIMEOUT)
                ): NumberSelector(
                    NumberSelectorConfig(min=3, max=255, step=1, unit_of_measurement="s", mode=NumberSelectorMode.BOX)
                ),
                vol.Required(
                    CONF_PULSE_LENGTH, default=opts.get(CONF_PULSE_LENGTH, DEFAULT_PULSE_LENGTH)
                ): NumberSelector(
                    NumberSelectorConfig(
                        min=0.01, max=65.5, step=0.01, unit_of_measurement="s", mode=NumberSelectorMode.BOX
                    )
                ),
                **{
                    vol.Required(k, default=opts.get(k, DEFAULT_SEQ[k])): NumberSelector(
                        NumberSelectorConfig(min=0, max=65.5, step=0.01, unit_of_measurement="s", mode=NumberSelectorMode.BOX)
                    )
                    for k in (CONF_SEQ_BEFORE, CONF_SEQ_PULSE, CONF_SEQ_AFTER)
                },
                vol.Optional(CONF_SPLIT_OUTPUTS, default=split): SelectSelector(
                    SelectSelectorConfig(
                        options=[SelectOptionDict(value=k, label=v) for k, v in drivers.items()],
                        multiple=True,
                        mode=SelectSelectorMode.LIST,
                    )
                ),
            }
        )
        return self.async_show_form(step_id="init", data_schema=schema)

"""Config and options flow for Battery Watch."""
from __future__ import annotations

from typing import Any

import voluptuous as vol

from homeassistant.config_entries import ConfigFlow, OptionsFlow
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers import selector

from .const import (
    CONF_DASHBOARD,
    CONF_EXCLUDE,
    CONF_NOTIFY_ENTITIES,
    CONF_NOTIFY_SERVICES,
    CONF_PERSISTENT,
    CONF_REMINDER_HOURS,
    CONF_THRESHOLD,
    DEFAULT_PERSISTENT,
    DEFAULT_REMINDER_HOURS,
    DEFAULT_THRESHOLD,
    DOMAIN,
)

_HIDDEN_SERVICES = {"send_message", "persistent_notification"}


def _notify_services(hass: HomeAssistant, current: list[str]) -> list[str]:
    """Names of legacy notify.* services (mobile_app_*, telegram, smtp, ...)."""
    try:
        services = hass.services.async_services_for_domain("notify")
    except AttributeError:  # older HA
        services = hass.services.async_services().get("notify", {})
    names = {n for n in services if n not in _HIDDEN_SERVICES}
    names.update(current)  # keep saved choices valid even if a service is offline
    return sorted(names)


def _has_notifier(data: dict[str, Any]) -> bool:
    return bool(
        data.get(CONF_NOTIFY_SERVICES)
        or data.get(CONF_NOTIFY_ENTITIES)
        or data.get(CONF_PERSISTENT)
    )


def _schema(hass: HomeAssistant, d: dict[str, Any]) -> vol.Schema:
    services = d.get(CONF_NOTIFY_SERVICES, [])
    return vol.Schema(
        {
            vol.Required(
                CONF_THRESHOLD, default=d.get(CONF_THRESHOLD, DEFAULT_THRESHOLD)
            ): selector.NumberSelector(
                selector.NumberSelectorConfig(
                    min=1,
                    max=99,
                    step=1,
                    mode=selector.NumberSelectorMode.SLIDER,
                    unit_of_measurement="%",
                )
            ),
            vol.Optional(
                CONF_NOTIFY_SERVICES, default=services
            ): selector.SelectSelector(
                selector.SelectSelectorConfig(
                    options=_notify_services(hass, services),
                    multiple=True,
                    custom_value=False,
                    mode=selector.SelectSelectorMode.DROPDOWN,
                )
            ),
            vol.Optional(
                CONF_NOTIFY_ENTITIES, default=d.get(CONF_NOTIFY_ENTITIES, [])
            ): selector.EntitySelector(
                selector.EntitySelectorConfig(domain="notify", multiple=True)
            ),
            vol.Required(
                CONF_PERSISTENT, default=d.get(CONF_PERSISTENT, DEFAULT_PERSISTENT)
            ): selector.BooleanSelector(),
            vol.Required(
                CONF_REMINDER_HOURS,
                default=d.get(CONF_REMINDER_HOURS, DEFAULT_REMINDER_HOURS),
            ): selector.NumberSelector(
                selector.NumberSelectorConfig(
                    min=0,
                    max=720,
                    step=1,
                    mode=selector.NumberSelectorMode.BOX,
                    unit_of_measurement="h",
                )
            ),
            vol.Required(
                CONF_DASHBOARD, default=d.get(CONF_DASHBOARD, True)
            ): selector.BooleanSelector(),
            vol.Optional(
                CONF_EXCLUDE, default=d.get(CONF_EXCLUDE, [])
            ): selector.EntitySelector(
                selector.EntitySelectorConfig(
                    domain=["sensor", "binary_sensor"],
                    device_class="battery",
                    multiple=True,
                )
            ),
        }
    )


class BatteryWatchConfigFlow(ConfigFlow, domain=DOMAIN):
    VERSION = 1

    async def async_step_user(self, user_input: dict[str, Any] | None = None):
        await self.async_set_unique_id(DOMAIN)
        self._abort_if_unique_id_configured()

        errors: dict[str, str] = {}
        if user_input is not None:
            if _has_notifier(user_input):
                return self.async_create_entry(
                    title="Battery Watch", data={}, options=user_input
                )
            errors["base"] = "no_notifier"

        return self.async_show_form(
            step_id="user",
            data_schema=_schema(self.hass, user_input or {}),
            errors=errors,
        )

    @staticmethod
    @callback
    def async_get_options_flow(config_entry):
        return BatteryWatchOptionsFlow()


class BatteryWatchOptionsFlow(OptionsFlow):
    async def async_step_init(self, user_input: dict[str, Any] | None = None):
        errors: dict[str, str] = {}
        if user_input is not None:
            if _has_notifier(user_input):
                return self.async_create_entry(data=user_input)
            errors["base"] = "no_notifier"

        return self.async_show_form(
            step_id="init",
            data_schema=_schema(self.hass, user_input or dict(self.config_entry.options)),
            errors=errors,
        )

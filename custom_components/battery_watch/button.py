"""Buttons for Battery Watch: test notification, report and manual check."""
from __future__ import annotations

from homeassistant.components.button import ButtonEntity
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.device_registry import DeviceEntryType, DeviceInfo
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from .const import DOMAIN
from .monitor import BatteryMonitor


async def async_setup_entry(
    hass: HomeAssistant, entry: ConfigEntry, async_add_entities: AddEntitiesCallback
) -> None:
    monitor: BatteryMonitor = hass.data[DOMAIN][entry.entry_id]
    async_add_entities(
        [
            _Button(monitor, entry, "test", "Send test notification",
                    "mdi:bell-ring", monitor.async_send_test),
            _Button(monitor, entry, "report", "Send battery report",
                    "mdi:format-list-bulleted", monitor.async_send_report),
            _Button(monitor, entry, "check", "Check batteries now",
                    "mdi:battery-search", monitor.async_evaluate),
        ]
    )


class _Button(ButtonEntity):
    _attr_has_entity_name = True
    _attr_should_poll = False

    def __init__(self, monitor, entry, key, name, icon, action) -> None:
        self._action = action
        self._attr_name = name
        self._attr_icon = icon
        self._attr_unique_id = f"{entry.entry_id}_btn_{key}"
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, entry.entry_id)},
            name="Battery Watch",
            entry_type=DeviceEntryType.SERVICE,
        )

    async def async_press(self) -> None:
        await self._action()

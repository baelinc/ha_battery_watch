"""Battery Watch: monitor every battery in Home Assistant and alert when low."""
from __future__ import annotations

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant, ServiceCall

from .const import (
    DOMAIN,
    SERVICE_CHECK_NOW,
    SERVICE_SEND_REPORT,
    SERVICE_SEND_TEST,
)
from .monitor import BatteryMonitor

PLATFORMS = ["sensor", "button"]


async def async_setup_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    monitor = BatteryMonitor(hass, entry)
    hass.data.setdefault(DOMAIN, {})[entry.entry_id] = monitor
    await monitor.async_start()

    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    entry.async_on_unload(entry.add_update_listener(_async_reload))

    if not hass.services.has_service(DOMAIN, SERVICE_CHECK_NOW):

        async def _check_now(_call: ServiceCall) -> None:
            for m in hass.data.get(DOMAIN, {}).values():
                await m.async_evaluate()

        async def _send_report(_call: ServiceCall) -> None:
            for m in hass.data.get(DOMAIN, {}).values():
                await m.async_send_report()

        async def _send_test(_call: ServiceCall) -> None:
            for m in hass.data.get(DOMAIN, {}).values():
                await m.async_send_test()

        hass.services.async_register(DOMAIN, SERVICE_SEND_TEST, _send_test)
        hass.services.async_register(DOMAIN, SERVICE_CHECK_NOW, _check_now)
        hass.services.async_register(DOMAIN, SERVICE_SEND_REPORT, _send_report)

    return True


async def async_unload_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    unloaded = await hass.config_entries.async_unload_platforms(entry, PLATFORMS)
    if unloaded:
        hass.data[DOMAIN].pop(entry.entry_id).async_stop()
        if not hass.data[DOMAIN]:
            hass.services.async_remove(DOMAIN, SERVICE_CHECK_NOW)
            hass.services.async_remove(DOMAIN, SERVICE_SEND_REPORT)
            hass.services.async_remove(DOMAIN, SERVICE_SEND_TEST)
    return unloaded


async def _async_reload(hass: HomeAssistant, entry: ConfigEntry) -> None:
    """Reload when options change so the new threshold applies immediately."""
    await hass.config_entries.async_reload(entry.entry_id)

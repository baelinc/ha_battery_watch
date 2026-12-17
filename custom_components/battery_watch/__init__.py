"""Battery Watch: monitor every battery in Home Assistant and alert when low."""
from __future__ import annotations

import logging
from pathlib import Path

from homeassistant.components import frontend
from homeassistant.components.http import StaticPathConfig
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant, ServiceCall

from .const import (
    CONF_DASHBOARD,
    DASHBOARD_URL,
    DOMAIN,
    PANEL_PATH,
    SERVICE_CHECK_NOW,
    SERVICE_SEND_REPORT,
    SERVICE_SEND_TEST,
)
from .monitor import BatteryMonitor

_LOGGER = logging.getLogger(__name__)
PLATFORMS = ["sensor", "button"]
_STATIC_KEY = f"{DOMAIN}_static_registered"
_PANEL_KEY = f"{DOMAIN}_panel_registered"


async def _async_setup_dashboard(hass: HomeAssistant, entry: ConfigEntry) -> None:
    """Serve the house dashboard and add it to the sidebar."""
    if not entry.options.get(CONF_DASHBOARD, True):
        return
    if not hass.data.get(_STATIC_KEY):
        await hass.http.async_register_static_paths(
            [
                StaticPathConfig(
                    DASHBOARD_URL,
                    str(Path(__file__).parent / "dashboard"),
                    cache_headers=False,
                )
            ]
        )
        hass.data[_STATIC_KEY] = True
    frontend.async_register_built_in_panel(
        hass,
        "custom",
        sidebar_title="Home",
        sidebar_icon="mdi:home-variant",
        frontend_url_path=PANEL_PATH,
        config={
            "_panel_custom": {
                "name": "house-dashboard-panel",
                "embed_iframe": False,
                "trust_external": False,
                "module_url": f"{DASHBOARD_URL}/panel.js",
            }
        },
        require_admin=False,
    )
    hass.data[_PANEL_KEY] = True


async def async_setup_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    monitor = BatteryMonitor(hass, entry)
    hass.data.setdefault(DOMAIN, {})[entry.entry_id] = monitor
    await monitor.async_start()
    try:  # the dashboard is optional; never let it break battery monitoring
        await _async_setup_dashboard(hass, entry)
    except Exception:  # noqa: BLE001
        _LOGGER.exception("Could not add the Home dashboard to the sidebar")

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
        if hass.data.pop(_PANEL_KEY, False):
            frontend.async_remove_panel(hass, PANEL_PATH, warn_if_unknown=False)
        if not hass.data[DOMAIN]:
            hass.services.async_remove(DOMAIN, SERVICE_CHECK_NOW)
            hass.services.async_remove(DOMAIN, SERVICE_SEND_REPORT)
            hass.services.async_remove(DOMAIN, SERVICE_SEND_TEST)
    return unloaded


async def _async_reload(hass: HomeAssistant, entry: ConfigEntry) -> None:
    """Reload when options change so the new threshold applies immediately."""
    await hass.config_entries.async_reload(entry.entry_id)

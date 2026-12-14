"""Summary sensors for Battery Watch."""
from __future__ import annotations

from typing import Any

from homeassistant.components.sensor import SensorEntity, SensorStateClass
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import PERCENTAGE
from homeassistant.core import HomeAssistant
from homeassistant.helpers.device_registry import DeviceEntryType, DeviceInfo
from homeassistant.helpers.dispatcher import async_dispatcher_connect
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from .const import DOMAIN
from .monitor import BatteryMonitor


async def async_setup_entry(
    hass: HomeAssistant, entry: ConfigEntry, async_add_entities: AddEntitiesCallback
) -> None:
    monitor: BatteryMonitor = hass.data[DOMAIN][entry.entry_id]
    async_add_entities(
        [LowBatteryCount(monitor, entry), LowestBattery(monitor, entry)]
    )


class _Base(SensorEntity):
    _attr_has_entity_name = True
    _attr_should_poll = False

    def __init__(self, monitor: BatteryMonitor, entry: ConfigEntry, key: str) -> None:
        self._monitor = monitor
        self._attr_unique_id = f"{entry.entry_id}_{key}"
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, entry.entry_id)},
            name="Battery Watch",
            entry_type=DeviceEntryType.SERVICE,
        )

    async def async_added_to_hass(self) -> None:
        self.async_on_remove(
            async_dispatcher_connect(
                self.hass, self._monitor.signal, self.async_write_ha_state
            )
        )


class LowBatteryCount(_Base):
    _attr_name = "Low batteries"
    _attr_icon = "mdi:battery-alert"
    _attr_native_unit_of_measurement = "devices"
    _attr_state_class = SensorStateClass.MEASUREMENT

    def __init__(self, monitor: BatteryMonitor, entry: ConfigEntry) -> None:
        super().__init__(monitor, entry, "low_count")

    @property
    def native_value(self) -> int:
        return sum(1 for b in self._monitor.batteries.values() if b["low"])

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        items = sorted(
            self._monitor.batteries.values(),
            key=lambda b: (b["level"] if b["level"] is not None else -1, b["name"]),
        )
        return {
            "threshold": self._monitor.threshold,
            "tracked_batteries": len(items),
            "low_batteries": [
                {"entity_id": b["entity_id"], "name": b["name"], "level": b["level"]}
                for b in items
                if b["low"]
            ],
        }


class LowestBattery(_Base):
    _attr_name = "Lowest battery"
    _attr_icon = "mdi:battery-low"
    _attr_native_unit_of_measurement = PERCENTAGE
    _attr_state_class = SensorStateClass.MEASUREMENT

    def __init__(self, monitor: BatteryMonitor, entry: ConfigEntry) -> None:
        super().__init__(monitor, entry, "lowest")

    def _lowest(self) -> dict[str, Any] | None:
        levels = [b for b in self._monitor.batteries.values() if b["level"] is not None]
        return min(levels, key=lambda b: b["level"]) if levels else None

    @property
    def native_value(self) -> float | None:
        low = self._lowest()
        return low["level"] if low else None

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        low = self._lowest()
        return {"entity_id": low["entity_id"], "name": low["name"]} if low else {}

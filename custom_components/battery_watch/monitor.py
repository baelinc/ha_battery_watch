"""Battery monitoring logic."""
from __future__ import annotations

from datetime import timedelta
import logging
import time
from typing import Any

from homeassistant.components import persistent_notification
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import (
    EVENT_STATE_CHANGED,
    STATE_ON,
    STATE_UNAVAILABLE,
    STATE_UNKNOWN,
)
from homeassistant.core import CALLBACK_TYPE, Event, HomeAssistant, callback
from homeassistant.helpers.dispatcher import async_dispatcher_send
from homeassistant.helpers.event import async_call_later, async_track_time_interval
from homeassistant.helpers.start import async_at_started
from homeassistant.helpers.storage import Store

from .const import (
    CONF_EXCLUDE,
    CONF_NOTIFY_ENTITIES,
    CONF_NOTIFY_SERVICES,
    CONF_PERSISTENT,
    CONF_REMINDER_HOURS,
    CONF_THRESHOLD,
    DEBOUNCE_SECONDS,
    DEFAULT_PERSISTENT,
    DEFAULT_REMINDER_HOURS,
    DEFAULT_THRESHOLD,
    DOMAIN,
    PERSISTENT_ID,
    SCAN_INTERVAL_MINUTES,
    STARTUP_DELAY_SECONDS,
)

_LOGGER = logging.getLogger(__name__)

TRACKED_DOMAINS = ("sensor", "binary_sensor")


class BatteryMonitor:
    """Tracks every battery entity and sends alerts."""

    def __init__(self, hass: HomeAssistant, entry: ConfigEntry) -> None:
        self.hass = hass
        self.entry = entry
        self.signal = f"{DOMAIN}_update_{entry.entry_id}"
        self.batteries: dict[str, dict[str, Any]] = {}
        self._notified: dict[str, float] = {}
        self._store: Store = Store(hass, 1, f"{DOMAIN}.{entry.entry_id}")
        self._unsubs: list[CALLBACK_TYPE] = []
        self._debounce: CALLBACK_TYPE | None = None

    # ---- options -------------------------------------------------------
    @property
    def options(self) -> dict[str, Any]:
        return self.entry.options

    @property
    def threshold(self) -> float:
        return float(self.options.get(CONF_THRESHOLD, DEFAULT_THRESHOLD))

    # ---- lifecycle -----------------------------------------------------
    async def async_start(self) -> None:
        data = await self._store.async_load() or {}
        self._notified = {k: float(v) for k, v in data.get("notified", {}).items()}

        self._unsubs.append(
            self.hass.bus.async_listen(
                EVENT_STATE_CHANGED,
                self._handle_state_change,
                event_filter=self._is_battery_event,
            )
        )
        self._unsubs.append(
            async_track_time_interval(
                self.hass,
                self._handle_interval,
                timedelta(minutes=SCAN_INTERVAL_MINUTES),
            )
        )

        async def _started(_hass: HomeAssistant) -> None:
            # Give integrations a moment to publish real battery values.
            self._unsubs.append(
                async_call_later(self.hass, STARTUP_DELAY_SECONDS, self._handle_interval)
            )

        # Populate the sensors immediately, notify after startup settles.
        self.batteries = self._scan()
        async_at_started(self.hass, _started)

    @callback
    def async_stop(self) -> None:
        if self._debounce:
            self._debounce()
            self._debounce = None
        for unsub in self._unsubs:
            unsub()
        self._unsubs.clear()

    # ---- event handling ------------------------------------------------
    @staticmethod
    @callback
    def _is_battery_event(data: Any) -> bool:
        if not str(data.get("entity_id", "")).startswith(
            tuple(f"{d}." for d in TRACKED_DOMAINS)
        ):
            return False
        for key in ("new_state", "old_state"):
            state = data.get(key)
            if state is not None and state.attributes.get("device_class") == "battery":
                return True
        return False

    @callback
    def _handle_state_change(self, _event: Event) -> None:
        if self._debounce:
            return  # a check is already queued

        @callback
        def _run(_now: Any) -> None:
            self._debounce = None
            self.hass.async_create_task(self.async_evaluate())

        self._debounce = async_call_later(self.hass, DEBOUNCE_SECONDS, _run)

    async def _handle_interval(self, _now: Any) -> None:
        await self.async_evaluate()

    # ---- scanning ------------------------------------------------------
    def _scan(self) -> dict[str, dict[str, Any]]:
        exclude = set(self.options.get(CONF_EXCLUDE, []))
        threshold = self.threshold
        found: dict[str, dict[str, Any]] = {}
        for domain in TRACKED_DOMAINS:
            for state in self.hass.states.async_all(domain):
                if state.attributes.get("device_class") != "battery":
                    continue
                if state.entity_id in exclude:
                    continue
                if state.state in (STATE_UNAVAILABLE, STATE_UNKNOWN):
                    continue
                level: float | None = None
                if domain == "sensor":
                    try:
                        level = float(state.state)
                    except ValueError:
                        continue
                    low = level < threshold
                else:  # binary_sensor: "on" means battery is low
                    low = state.state == STATE_ON
                found[state.entity_id] = {
                    "entity_id": state.entity_id,
                    "name": state.name,
                    "level": level,
                    "low": low,
                }
        return found

    # ---- evaluation ----------------------------------------------------
    async def async_evaluate(self) -> None:
        self.batteries = self._scan()
        low = {k: v for k, v in self.batteries.items() if v["low"]}
        now = time.time()
        reminder_s = float(
            self.options.get(CONF_REMINDER_HOURS, DEFAULT_REMINDER_HOURS)
        ) * 3600

        changed = False
        for entity_id in list(self._notified):
            if entity_id not in low:  # recovered or removed
                del self._notified[entity_id]
                changed = True

        due: list[dict[str, Any]] = []
        for entity_id, info in low.items():
            last = self._notified.get(entity_id)
            if last is None or (reminder_s > 0 and now - last >= reminder_s):
                due.append(info)
                self._notified[entity_id] = now
                changed = True

        if changed:
            await self._store.async_save({"notified": self._notified})

        use_persistent = self.options.get(CONF_PERSISTENT, DEFAULT_PERSISTENT)
        if use_persistent:
            if low and (due or changed):
                persistent_notification.async_create(
                    self.hass,
                    self._format(sorted(low.values(), key=_sort_key)),
                    title=f"Low battery ({len(low)})",
                    notification_id=PERSISTENT_ID,
                )
            elif not low:
                persistent_notification.async_dismiss(self.hass, PERSISTENT_ID)

        if due:
            await self._async_send(
                f"Low battery alert ({len(due)})",
                self._format(sorted(due, key=_sort_key)),
            )

        async_dispatcher_send(self.hass, self.signal)

    async def async_send_report(self) -> None:
        self.batteries = self._scan()
        items = sorted(self.batteries.values(), key=_sort_key)
        if not items:
            message = "No battery devices found."
        else:
            message = "\n".join(
                f"• {b['name']}: {_fmt(b)}{' ⚠️' if b['low'] else ''}" for b in items
            )
        await self._async_send(
            "Battery report", message, include_persistent=True
        )
        async_dispatcher_send(self.hass, self.signal)

    async def async_send_test(self) -> None:
        """Send a test message through every configured notifier."""
        self.batteries = self._scan()
        low = sum(1 for b in self.batteries.values() if b["low"])
        message = (
            "This is a test from Battery Watch. Your notifications are working.\n"
            f"Threshold: {self.threshold:.0f}% · Tracking {len(self.batteries)} "
            f"batteries · {low} low right now."
        )
        await self._async_send(
            "Battery Watch test", message, include_persistent=True, suffix="test"
        )
        async_dispatcher_send(self.hass, self.signal)

    # ---- notifying -----------------------------------------------------
    @staticmethod
    def _format(items: list[dict[str, Any]]) -> str:
        return "\n".join(f"🔋 {b['name']}: {_fmt(b)}" for b in items)

    async def _async_send(
        self,
        title: str,
        message: str,
        include_persistent: bool = False,
        suffix: str = "report",
    ) -> None:
        for service in self.options.get(CONF_NOTIFY_SERVICES, []):
            try:
                await self.hass.services.async_call(
                    "notify",
                    service,
                    {"title": title, "message": message},
                    blocking=True,
                )
            except Exception:  # noqa: BLE001 - never let one notifier break the rest
                _LOGGER.exception("Failed to send via notify.%s", service)

        entities = self.options.get(CONF_NOTIFY_ENTITIES, [])
        if entities:
            try:
                await self.hass.services.async_call(
                    "notify",
                    "send_message",
                    {"title": title, "message": message},
                    target={"entity_id": entities},
                    blocking=True,
                )
            except Exception:  # noqa: BLE001
                _LOGGER.exception("Failed to send via notify entities %s", entities)

        if include_persistent and self.options.get(
            CONF_PERSISTENT, DEFAULT_PERSISTENT
        ):
            persistent_notification.async_create(
                self.hass,
                message,
                title=title,
                notification_id=f"{PERSISTENT_ID}_{suffix}",
            )


def _fmt(b: dict[str, Any]) -> str:
    return f"{b['level']:.0f}%" if b["level"] is not None else "LOW"


def _sort_key(b: dict[str, Any]) -> tuple[float, str]:
    return (b["level"] if b["level"] is not None else -1.0, b["name"])

"""Constants for Battery Watch."""

DOMAIN = "battery_watch"

CONF_THRESHOLD = "threshold"
CONF_NOTIFY_SERVICES = "notify_services"
CONF_NOTIFY_ENTITIES = "notify_entities"
CONF_PERSISTENT = "persistent_notification"
CONF_REMINDER_HOURS = "reminder_hours"
CONF_EXCLUDE = "exclude_entities"
CONF_DASHBOARD = "show_dashboard"

DEFAULT_THRESHOLD = 20
DEFAULT_REMINDER_HOURS = 24
DEFAULT_PERSISTENT = True

PERSISTENT_ID = "battery_watch_low"
SCAN_INTERVAL_MINUTES = 30
DEBOUNCE_SECONDS = 5
STARTUP_DELAY_SECONDS = 30

SERVICE_CHECK_NOW = "check_now"
SERVICE_SEND_REPORT = "send_report"
SERVICE_SEND_TEST = "send_test"

DASHBOARD_URL = "/battery_watch/dashboard"
PANEL_PATH = "house"

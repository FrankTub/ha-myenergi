"""Constants for myenergi."""

from datetime import timedelta

# Base component constants
NAME = "myenergi"
DOMAIN = "myenergi"
DOMAIN_DATA = f"{DOMAIN}_data"
VERSION = "0.2.1-fork.2"

ATTRIBUTION = "Data provided by myenergi"
ISSUE_URL = "https://github.com/FrankTub/ha-myenergi/issues"

# Icons
ICON = "mdi:format-quote-close"

# Platforms
SENSOR = "sensor"
BINARY_SENSOR = "binary_sensor"
SELECT = "select"
NUMBER = "number"
SWITCH = "switch"
PLATFORMS = [SENSOR, BINARY_SENSOR, SELECT, NUMBER, SWITCH]


# Configuration and options
CONF_SCAN_INTERVAL = "scan_interval"
CONF_USERNAME = "username"
CONF_PASSWORD = "password"
CONF_APP_EMAIL = "app_email"
CONF_APP_PASSWORD = "app_password"
CONF_CAR_BATTERY_SENSOR = "car_battery_sensor"

# Minimum charge level
MIN_CHARGE_LEVEL_MIN = 20
MIN_CHARGE_LEVEL_MAX = 100
MIN_CHARGE_LEVEL_STEP = 5
MIN_CHARGE_LEVEL_DEFAULT = 60
MIN_CHARGE_STALE_AFTER = timedelta(minutes=30)
MIN_CHARGE_KEYS = ("minimum_charge_level", "minimum_charge_active")
CHARGE_MODE_FAST = "Fast"
CHARGE_MODE_ECO_PLUS = "Eco+"
PHASE_SETTING_AUTO = "auto"
EV_DISCONNECTED = "EV Disconnected"

# Defaults
DEFAULT_NAME = DOMAIN


STARTUP_MESSAGE = f"""
-------------------------------------------------------------------
{NAME}
Version: {VERSION}
This is a custom integration!
If you have any issues with this you need to open an issue here:
{ISSUE_URL}
-------------------------------------------------------------------
"""

"""Constants for the Anova Precision Oven integration."""

from __future__ import annotations

from datetime import timedelta

from homeassistant.const import Platform

DOMAIN = "anova_oven"

PLATFORMS = [
    Platform.CLIMATE,
    Platform.SENSOR,
]

# Configuration
CONF_REFRESH_TOKEN = "refresh_token"

# Firebase API (for token exchange)
FIREBASE_API_KEY = "AIzaSyDQiOP2fTR9zvFcag2kSbcmG9zPh6gZhHw"
FIREBASE_TOKEN_URL = "https://securetoken.googleapis.com/v1/token"

# WebSocket API
WEBSOCKET_URL = "wss://devices.anovaculinary.io"
WEBSOCKET_PROTOCOL = "ANOVA_V2"
WEBSOCKET_SUPPORTED_ACCESSORIES = "APO"
WEBSOCKET_PLATFORM = "ios"

# Token refresh
TOKEN_EXPIRY_BUFFER = timedelta(minutes=5)  # Refresh 5 min before expiry

# WebSocket Commands
CMD_APO_START = "CMD_APO_START"
CMD_APO_STOP = "CMD_APO_STOP"
CMD_APO_UPDATE_COOK_STAGE = "CMD_APO_UPDATE_COOK_STAGE"
CMD_APO_SET_LAMP = "CMD_APO_SET_LAMP"

# WebSocket Events
EVENT_APO_STATE = "EVENT_APO_STATE"
EVENT_APO_WIFI_LIST = "EVENT_APO_WIFI_LIST"

# Service names
SERVICE_START_COOK = "start_cook"
SERVICE_STOP_COOK = "stop_cook"

# Temperature limits
MIN_TEMP_CELSIUS = 25  # Minimum sous vide temperature
MAX_TEMP_CELSIUS = 250  # Maximum oven temperature
DEFAULT_FAN_SPEED = 100  # Default fan speed percentage
DEFAULT_STEAM_PERCENTAGE = 0  # Default steam percentage (dry mode)

# Reconnection settings
WEBSOCKET_RECONNECT_DELAY = 5  # Seconds to wait before reconnecting
MAX_RECONNECT_ATTEMPTS = 5

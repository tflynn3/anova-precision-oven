"""API client for the Anova Precision Oven."""

from __future__ import annotations

import asyncio
from collections.abc import Callable
import contextlib
from datetime import datetime, timedelta
import json
import logging
from typing import Any
from urllib.parse import urlencode
import uuid

import aiohttp

from .const import (
    CMD_APO_SET_LAMP,
    CMD_APO_START,
    CMD_APO_STOP,
    CMD_APO_UPDATE_COOK_STAGE,
    DEFAULT_FAN_SPEED,
    DEFAULT_STEAM_PERCENTAGE,
    EVENT_APO_STATE,
    FIREBASE_API_KEY,
    FIREBASE_TOKEN_URL,
    MAX_RECONNECT_ATTEMPTS,
    TOKEN_EXPIRY_BUFFER,
    WEBSOCKET_PLATFORM,
    WEBSOCKET_PROTOCOL,
    WEBSOCKET_RECONNECT_DELAY,
    WEBSOCKET_SUPPORTED_ACCESSORIES,
    WEBSOCKET_URL,
)
from .models import AnovaOvenStage, AnovaOvenState, HeatingElement

_LOGGER = logging.getLogger(__name__)


class AnovaOvenAuthError(Exception):
    """Authentication error with the Anova API."""


class AnovaOvenConnectionError(Exception):
    """Connection error with the Anova API."""


class AnovaOvenApi:
    """API client for the Anova Precision Oven."""

    def __init__(
        self,
        session: aiohttp.ClientSession,
        refresh_token: str,
    ) -> None:
        """Initialize the API client."""
        self._external_session = session
        self._refresh_token = refresh_token
        self._access_token: str | None = None
        self._token_expiry: datetime | None = None
        self._websocket: aiohttp.ClientWebSocketResponse | None = None
        self._devices: dict[str, AnovaOvenState] = {}
        self._state_callbacks: list[Callable[[str, AnovaOvenState], None]] = []
        self._reconnect_task: asyncio.Task | None = None
        self._listen_task: asyncio.Task | None = None
        self._running = False
        self._reconnect_attempts = 0
        # Create our own session with ThreadedResolver to avoid aiodns Python 3.13 issues
        self._own_session: aiohttp.ClientSession | None = None

    def _get_session(self) -> aiohttp.ClientSession:
        """Get or create a session with ThreadedResolver."""
        if self._own_session is None or self._own_session.closed:
            resolver = aiohttp.ThreadedResolver()
            connector = aiohttp.TCPConnector(resolver=resolver)
            self._own_session = aiohttp.ClientSession(connector=connector)
        return self._own_session

    @property
    def _session(self) -> aiohttp.ClientSession:
        """Return the session to use for requests."""
        return self._get_session()

    @property
    def devices(self) -> dict[str, AnovaOvenState]:
        """Return the discovered devices."""
        return self._devices

    def add_state_callback(
        self, callback: Callable[[str, AnovaOvenState], None]
    ) -> None:
        """Add a callback for state updates."""
        self._state_callbacks.append(callback)

    def remove_state_callback(
        self, callback: Callable[[str, AnovaOvenState], None]
    ) -> None:
        """Remove a state callback."""
        if callback in self._state_callbacks:
            self._state_callbacks.remove(callback)

    async def authenticate(self) -> None:
        """Exchange refresh token for access token."""
        try:
            async with self._session.post(
                f"{FIREBASE_TOKEN_URL}?key={FIREBASE_API_KEY}",
                data={
                    "grant_type": "refresh_token",
                    "refresh_token": self._refresh_token,
                },
            ) as resp:
                if resp.status == 400:
                    error_data = await resp.json()
                    error_msg = error_data.get("error", {}).get(
                        "message", "Invalid token"
                    )
                    raise AnovaOvenAuthError(f"Authentication failed: {error_msg}")

                resp.raise_for_status()
                data = await resp.json()

                self._access_token = data["access_token"]
                # Update refresh token if a new one was provided
                if "refresh_token" in data:
                    self._refresh_token = data["refresh_token"]

                # Token expires in seconds
                expires_in = int(data.get("expires_in", 3600))
                self._token_expiry = datetime.now() + timedelta(seconds=expires_in)

                _LOGGER.debug(
                    "Successfully authenticated, token expires in %d seconds",
                    expires_in,
                )

        except aiohttp.ClientError as err:
            raise AnovaOvenConnectionError(
                f"Failed to connect to authentication server: {err}"
            ) from err

    async def _ensure_token_valid(self) -> None:
        """Ensure the access token is valid, refreshing if needed."""
        if (
            self._token_expiry is None
            or datetime.now() >= self._token_expiry - TOKEN_EXPIRY_BUFFER
        ):
            await self.authenticate()

    def _build_websocket_url(self) -> str:
        """Build the WebSocket URL with query parameters."""
        params = {
            "token": self._access_token,
            "supportedAccessories": WEBSOCKET_SUPPORTED_ACCESSORIES,
            "platform": WEBSOCKET_PLATFORM,
        }
        return f"{WEBSOCKET_URL}?{urlencode(params)}"

    async def connect(self) -> None:
        """Connect to the WebSocket API."""
        await self._ensure_token_valid()

        try:
            self._websocket = await self._session.ws_connect(
                self._build_websocket_url(),
                protocols=[WEBSOCKET_PROTOCOL],
            )
            self._running = True
            self._reconnect_attempts = 0
            _LOGGER.debug("Connected to Anova WebSocket")

            # Start listening for messages
            self._listen_task = asyncio.create_task(self._listen())

        except aiohttp.ClientError as err:
            raise AnovaOvenConnectionError(
                f"Failed to connect to WebSocket: {err}"
            ) from err

    async def disconnect(self) -> None:
        """Disconnect from the WebSocket API."""
        self._running = False

        if self._listen_task:
            self._listen_task.cancel()
            with contextlib.suppress(asyncio.CancelledError):
                await self._listen_task
            self._listen_task = None

        if self._reconnect_task:
            self._reconnect_task.cancel()
            with contextlib.suppress(asyncio.CancelledError):
                await self._reconnect_task
            self._reconnect_task = None

        if self._websocket and not self._websocket.closed:
            await self._websocket.close()
            self._websocket = None

        # Close our own session
        if self._own_session and not self._own_session.closed:
            await self._own_session.close()
            self._own_session = None

        _LOGGER.debug("Disconnected from Anova WebSocket")

    async def _listen(self) -> None:
        """Listen for WebSocket messages."""
        if not self._websocket:
            return

        try:
            async for msg in self._websocket:
                if msg.type == aiohttp.WSMsgType.TEXT:
                    await self._handle_message(msg.data)
                elif msg.type == aiohttp.WSMsgType.ERROR:
                    _LOGGER.error("WebSocket error: %s", msg.data)
                    break
                elif msg.type in (
                    aiohttp.WSMsgType.CLOSE,
                    aiohttp.WSMsgType.CLOSED,
                    aiohttp.WSMsgType.CLOSING,
                ):
                    _LOGGER.debug("WebSocket closed")
                    break
        except asyncio.CancelledError:
            raise
        except (aiohttp.ClientError, json.JSONDecodeError) as err:
            _LOGGER.error("Error in WebSocket listener: %s", err)

        # Attempt to reconnect if we're still supposed to be running
        if self._running:
            self._reconnect_task = asyncio.create_task(self._reconnect())

    async def _reconnect(self) -> None:
        """Attempt to reconnect to the WebSocket."""
        while self._running and self._reconnect_attempts < MAX_RECONNECT_ATTEMPTS:
            self._reconnect_attempts += 1
            _LOGGER.info(
                "Attempting to reconnect (attempt %d/%d)",
                self._reconnect_attempts,
                MAX_RECONNECT_ATTEMPTS,
            )

            await asyncio.sleep(WEBSOCKET_RECONNECT_DELAY)

            try:
                await self.connect()
            except (AnovaOvenAuthError, AnovaOvenConnectionError) as err:
                _LOGGER.warning("Reconnection failed: %s", err)
            else:
                return

        if self._running:
            _LOGGER.error(
                "Failed to reconnect after %d attempts", MAX_RECONNECT_ATTEMPTS
            )

    async def _handle_message(self, data: str) -> None:
        """Handle an incoming WebSocket message."""
        try:
            message = json.loads(data)
        except json.JSONDecodeError as err:
            _LOGGER.error("Failed to parse WebSocket message: %s", err)
            return

        command = message.get("command")
        payload = message.get("payload", {})

        if command == EVENT_APO_STATE:
            await self._handle_state_event(payload)
        else:
            _LOGGER.debug("Received unknown command: %s", command)

    async def _handle_state_event(self, payload: dict) -> None:
        """Handle an oven state event."""
        device_id = payload.get("cookerId")
        if not device_id:
            _LOGGER.warning("Received state event without device ID")
            return

        state = AnovaOvenState.from_websocket_event(device_id, payload)
        self._devices[device_id] = state

        # Notify callbacks
        for callback in self._state_callbacks:
            try:
                callback(device_id, state)
            except (TypeError, ValueError, AttributeError) as err:
                _LOGGER.error("Error in state callback: %s", err)

    async def _send_command(
        self,
        command: str,
        device_id: str,
        inner_payload: dict[str, Any] | None = None,
    ) -> None:
        """Send a command to the WebSocket.

        The Anova API expects commands in this format:
        {
            "command": "CMD_...",
            "requestId": "<uuid>",
            "payload": {
                "id": "<device_id>",
                "type": "CMD_...",
                "payload": { ... inner payload ... }
            }
        }
        """
        if not self._websocket or self._websocket.closed:
            raise AnovaOvenConnectionError("WebSocket is not connected")

        request_id = str(uuid.uuid4())

        message: dict[str, Any] = {
            "command": command,
            "requestId": request_id,
            "payload": {
                "id": device_id,
                "type": command,
            },
        }

        if inner_payload:
            message["payload"]["payload"] = inner_payload

        _LOGGER.debug("Sending command: %s with payload: %s", command, message)
        await self._websocket.send_json(message)

    async def start_cook(
        self,
        device_id: str,
        temperature: float,
        *,
        steam_percentage: int = DEFAULT_STEAM_PERCENTAGE,
        fan_speed: int = DEFAULT_FAN_SPEED,
        timer_seconds: int = 0,
        probe_target_temperature: float | None = None,
        heating_elements: list[HeatingElement] | None = None,
    ) -> None:
        """Start a cook on the oven."""
        if heating_elements is None:
            heating_elements = [HeatingElement.TOP, HeatingElement.BOTTOM]

        # Determine steam mode
        if steam_percentage == 0:
            steam_mode = "off"
            temp_mode = "dry"
        elif steam_percentage == 100:
            steam_mode = "steam-generator-mode-full-steam"
            temp_mode = "wet"
        else:
            steam_mode = "steam-generator-mode-steam-bake"
            temp_mode = "dry"

        stage: dict[str, Any] = {
            "id": str(uuid.uuid4()),
            "type": "cook",
            "userActionRequired": False,
            "temperatureBulbs": {
                "mode": temp_mode,
                "dry": {
                    "setpoint": {"celsius": temperature},
                },
            },
            "heatingElements": {
                "top": {"on": HeatingElement.TOP in heating_elements},
                "bottom": {"on": HeatingElement.BOTTOM in heating_elements},
                "rear": {"on": HeatingElement.REAR in heating_elements},
            },
            "fan": {"speed": fan_speed},
            "vent": {"open": False},
            "steamGenerators": {"mode": steam_mode},
        }

        if timer_seconds > 0:
            stage["timer"] = {"initial": timer_seconds, "current": timer_seconds}

        if probe_target_temperature is not None:
            stage["temperatureProbe"] = {
                "setpoint": {"celsius": probe_target_temperature}
            }

        inner_payload = {
            "cookId": f"ios-{uuid.uuid4()}",
            "stages": [stage],
        }

        await self._send_command(CMD_APO_START, device_id, inner_payload)

    async def stop_cook(self, device_id: str) -> None:
        """Stop the current cook."""
        await self._send_command(CMD_APO_STOP, device_id)

    async def update_stage(
        self, device_id: str, stage: AnovaOvenStage, stage_index: int = 0
    ) -> None:
        """Update the current cooking stage."""
        # Determine steam mode
        if stage.steam_percentage == 0:
            steam_mode = "off"
            temp_mode = "dry"
        elif stage.steam_percentage == 100:
            steam_mode = "steam-generator-mode-full-steam"
            temp_mode = "wet"
        else:
            steam_mode = "steam-generator-mode-steam-bake"
            temp_mode = "dry"

        stage_data: dict[str, Any] = {
            "id": str(uuid.uuid4()),
            "type": "cook",
            "userActionRequired": False,
            "temperatureBulbs": {
                "mode": temp_mode,
                "dry": {
                    "setpoint": {"celsius": stage.temperature},
                },
            },
            "heatingElements": {
                "top": {"on": HeatingElement.TOP in stage.heating_elements},
                "bottom": {"on": HeatingElement.BOTTOM in stage.heating_elements},
                "rear": {"on": HeatingElement.REAR in stage.heating_elements},
            },
            "fan": {"speed": stage.fan_speed},
            "vent": {"open": False},
            "steamGenerators": {"mode": steam_mode},
        }

        if stage.timer_seconds > 0:
            stage_data["timer"] = {
                "initial": stage.timer_seconds,
                "current": stage.timer_seconds,
            }

        if stage.probe_target_temperature is not None:
            stage_data["temperatureProbe"] = {
                "setpoint": {"celsius": stage.probe_target_temperature}
            }

        inner_payload = {
            "stageIndex": stage_index,
            "stage": stage_data,
        }

        await self._send_command(CMD_APO_UPDATE_COOK_STAGE, device_id, inner_payload)

    async def set_lamp(self, device_id: str, on: bool) -> None:
        """Turn the oven lamp on or off."""
        await self._send_command(
            CMD_APO_SET_LAMP,
            device_id,
            {"on": on},
        )

    async def set_temperature(self, device_id: str, temperature: float) -> None:
        """Update the target temperature of the current cook."""
        device = self._devices.get(device_id)
        if not device:
            raise AnovaOvenConnectionError(f"Device {device_id} not found")

        # Create a stage with updated temperature but keep other settings
        stage = AnovaOvenStage(
            temperature=temperature,
            steam_percentage=device.steam_percentage,
            fan_speed=device.fan_speed,
            heating_elements=[HeatingElement.TOP, HeatingElement.BOTTOM],
            timer_seconds=device.timer_remaining_seconds,
            probe_target_temperature=device.probe_target_temperature,
        )

        await self.update_stage(device_id, stage)

    @property
    def refresh_token(self) -> str:
        """Return the current refresh token."""
        return self._refresh_token

    @property
    def is_connected(self) -> bool:
        """Return True if connected to WebSocket."""
        return self._websocket is not None and not self._websocket.closed

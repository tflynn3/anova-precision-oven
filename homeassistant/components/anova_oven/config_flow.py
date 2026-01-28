"""Config flow for the Anova Precision Oven integration."""

from __future__ import annotations

import asyncio
from collections.abc import Mapping
import logging
from typing import Any

import voluptuous as vol

from homeassistant.config_entries import ConfigFlow, ConfigFlowResult
from homeassistant.data_entry_flow import AbortFlow
from homeassistant.helpers.aiohttp_client import async_get_clientsession

from .api import AnovaOvenApi, AnovaOvenAuthError, AnovaOvenConnectionError
from .const import CONF_REFRESH_TOKEN, DOMAIN

_LOGGER = logging.getLogger(__name__)

STEP_USER_DATA_SCHEMA = vol.Schema(
    {
        vol.Required(CONF_REFRESH_TOKEN): str,
    }
)


class AnovaOvenConfigFlow(ConfigFlow, domain=DOMAIN):
    """Handle a config flow for Anova Precision Oven."""

    VERSION = 1
    MINOR_VERSION = 1

    async def async_step_user(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Handle the initial step where user provides the refresh token."""
        errors: dict[str, str] = {}

        if user_input is not None:
            refresh_token = user_input[CONF_REFRESH_TOKEN].strip()

            # Try to authenticate with the provided token
            session = async_get_clientsession(self.hass)
            api = AnovaOvenApi(session, refresh_token)

            try:
                await api.authenticate()
            except AnovaOvenAuthError:
                errors["base"] = "invalid_auth"
            except AnovaOvenConnectionError:
                errors["base"] = "cannot_connect"
            except Exception:
                _LOGGER.exception("Unexpected error during authentication")
                errors["base"] = "unknown"
            else:
                # Try to connect to WebSocket to discover devices
                try:
                    await api.connect()

                    # Wait a short time for device discovery
                    await asyncio.sleep(3)

                    # Check if we found any devices
                    if not api.devices:
                        await api.disconnect()
                        errors["base"] = "no_devices"
                    else:
                        # Get the first device ID for unique identification
                        device_id = list(api.devices.keys())[0]
                        await api.disconnect()

                        # Use device ID as unique ID
                        await self.async_set_unique_id(device_id)
                        self._abort_if_unique_id_configured()

                        return self.async_create_entry(
                            title="Anova Precision Oven",
                            data={CONF_REFRESH_TOKEN: api.refresh_token},
                        )

                except AnovaOvenConnectionError:
                    errors["base"] = "cannot_connect"
                except AbortFlow:
                    raise
                except Exception:
                    _LOGGER.exception("Unexpected error during device discovery")
                    errors["base"] = "unknown"

        return self.async_show_form(
            step_id="user",
            data_schema=STEP_USER_DATA_SCHEMA,
            errors=errors,
            description_placeholders={
                "docs_url": "https://github.com/bogd/anova-oven-api"
            },
        )

    async def async_step_reauth(
        self, entry_data: Mapping[str, Any]
    ) -> ConfigFlowResult:
        """Handle reauthentication when the token becomes invalid."""
        return await self.async_step_reauth_confirm()

    async def async_step_reauth_confirm(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Handle reauthentication confirmation."""
        errors: dict[str, str] = {}

        if user_input is not None:
            refresh_token = user_input[CONF_REFRESH_TOKEN].strip()

            session = async_get_clientsession(self.hass)
            api = AnovaOvenApi(session, refresh_token)

            try:
                await api.authenticate()
            except AnovaOvenAuthError:
                errors["base"] = "invalid_auth"
            except AnovaOvenConnectionError:
                errors["base"] = "cannot_connect"
            except Exception:
                _LOGGER.exception("Unexpected error during reauthentication")
                errors["base"] = "unknown"
            else:
                # Update the existing config entry with the new token
                reauth_entry = self._get_reauth_entry()
                return self.async_update_reload_and_abort(
                    reauth_entry,
                    data={CONF_REFRESH_TOKEN: api.refresh_token},
                )

        return self.async_show_form(
            step_id="reauth_confirm",
            data_schema=STEP_USER_DATA_SCHEMA,
            errors=errors,
            description_placeholders={
                "docs_url": "https://github.com/bogd/anova-oven-api"
            },
        )

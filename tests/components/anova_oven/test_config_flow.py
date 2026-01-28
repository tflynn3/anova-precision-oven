"""Test Anova Precision Oven config flow."""

from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from homeassistant import config_entries
from homeassistant.components.anova_oven.const import CONF_REFRESH_TOKEN, DOMAIN
from homeassistant.core import HomeAssistant
from homeassistant.data_entry_flow import FlowResultType

from . import CONF_INPUT


async def test_flow_user_success(
    hass: HomeAssistant, mock_anova_oven_api: MagicMock
) -> None:
    """Test successful user flow."""
    result = await hass.config_entries.flow.async_init(
        DOMAIN,
        context={"source": config_entries.SOURCE_USER},
    )
    assert result["type"] is FlowResultType.FORM
    assert result["step_id"] == "user"

    result = await hass.config_entries.flow.async_configure(
        result["flow_id"],
        user_input=CONF_INPUT,
    )

    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert result["title"] == "Anova Precision Oven"
    assert result["data"] == {
        CONF_REFRESH_TOKEN: CONF_INPUT[CONF_REFRESH_TOKEN],
    }


@pytest.mark.parametrize(
    "ignore_translations",
    ["component.anova_oven.config.error.invalid_auth"],
)
async def test_flow_invalid_auth(hass: HomeAssistant) -> None:
    """Test flow with invalid authentication."""
    from homeassistant.components.anova_oven.api import AnovaOvenAuthError

    with patch(
        "homeassistant.components.anova_oven.config_flow.AnovaOvenApi",
        autospec=True,
    ) as mock_api_class:
        mock_api = MagicMock()
        mock_api.authenticate = AsyncMock(
            side_effect=AnovaOvenAuthError("Invalid token")
        )
        mock_api_class.return_value = mock_api

        result = await hass.config_entries.flow.async_init(
            DOMAIN,
            context={"source": config_entries.SOURCE_USER},
        )
        result = await hass.config_entries.flow.async_configure(
            result["flow_id"],
            user_input=CONF_INPUT,
        )

        assert result["type"] is FlowResultType.FORM
        assert result["errors"] == {"base": "invalid_auth"}


@pytest.mark.parametrize(
    "ignore_translations",
    ["component.anova_oven.config.error.no_devices"],
)
async def test_flow_no_devices(hass: HomeAssistant) -> None:
    """Test flow with no devices found."""
    with patch(
        "homeassistant.components.anova_oven.config_flow.AnovaOvenApi",
        autospec=True,
    ) as mock_api_class:
        mock_api = MagicMock()
        mock_api.authenticate = AsyncMock()
        mock_api.connect = AsyncMock()
        mock_api.disconnect = AsyncMock()
        mock_api.devices = {}
        mock_api_class.return_value = mock_api

        result = await hass.config_entries.flow.async_init(
            DOMAIN,
            context={"source": config_entries.SOURCE_USER},
        )
        result = await hass.config_entries.flow.async_configure(
            result["flow_id"],
            user_input=CONF_INPUT,
        )

        assert result["type"] is FlowResultType.FORM
        assert result["errors"] == {"base": "no_devices"}


@pytest.mark.parametrize(
    "ignore_translations",
    ["component.anova_oven.config.error.cannot_connect"],
)
async def test_flow_connection_error(hass: HomeAssistant) -> None:
    """Test flow with connection error."""
    from homeassistant.components.anova_oven.api import AnovaOvenConnectionError

    with patch(
        "homeassistant.components.anova_oven.config_flow.AnovaOvenApi",
        autospec=True,
    ) as mock_api_class:
        mock_api = MagicMock()
        mock_api.authenticate = AsyncMock(
            side_effect=AnovaOvenConnectionError("Connection failed")
        )
        mock_api_class.return_value = mock_api

        result = await hass.config_entries.flow.async_init(
            DOMAIN,
            context={"source": config_entries.SOURCE_USER},
        )
        result = await hass.config_entries.flow.async_configure(
            result["flow_id"],
            user_input=CONF_INPUT,
        )

        assert result["type"] is FlowResultType.FORM
        assert result["errors"] == {"base": "cannot_connect"}


@pytest.mark.parametrize(
    "ignore_translations",
    ["component.anova_oven.config.error.unknown"],
)
async def test_flow_unknown_error(hass: HomeAssistant) -> None:
    """Test flow with unknown error."""
    with patch(
        "homeassistant.components.anova_oven.config_flow.AnovaOvenApi",
        autospec=True,
    ) as mock_api_class:
        mock_api = MagicMock()
        mock_api.authenticate = AsyncMock(side_effect=Exception("Unknown error"))
        mock_api_class.return_value = mock_api

        result = await hass.config_entries.flow.async_init(
            DOMAIN,
            context={"source": config_entries.SOURCE_USER},
        )
        result = await hass.config_entries.flow.async_configure(
            result["flow_id"],
            user_input=CONF_INPUT,
        )

        assert result["type"] is FlowResultType.FORM
        assert result["errors"] == {"base": "unknown"}


@pytest.mark.parametrize(
    "ignore_translations",
    ["component.anova_oven.config.abort.already_configured"],
)
async def test_flow_already_configured(
    hass: HomeAssistant, mock_anova_oven_api: MagicMock, mock_config_entry
) -> None:
    """Test flow when already configured."""
    result = await hass.config_entries.flow.async_init(
        DOMAIN,
        context={"source": config_entries.SOURCE_USER},
    )
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"],
        user_input=CONF_INPUT,
    )

    assert result["type"] is FlowResultType.ABORT
    assert result["reason"] == "already_configured"

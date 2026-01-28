"""Test Anova Precision Oven integration setup."""

from unittest.mock import AsyncMock, MagicMock, patch

from homeassistant.config_entries import ConfigEntryState
from homeassistant.core import HomeAssistant

from tests.common import MockConfigEntry


async def test_setup_entry_success(
    hass: HomeAssistant,
    mock_anova_oven_api: MagicMock,
    mock_config_entry: MockConfigEntry,
) -> None:
    """Test successful setup of config entry."""
    await hass.config_entries.async_setup(mock_config_entry.entry_id)
    await hass.async_block_till_done()

    assert mock_config_entry.state is ConfigEntryState.LOADED
    mock_anova_oven_api.authenticate.assert_called_once()
    mock_anova_oven_api.connect.assert_called_once()


async def test_setup_entry_auth_error(
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
) -> None:
    """Test setup with authentication error triggers reauth."""
    from homeassistant.components.anova_oven.api import AnovaOvenAuthError

    with patch(
        "homeassistant.components.anova_oven.AnovaOvenApi",
        autospec=True,
    ) as mock_api_class:
        mock_api = MagicMock()
        mock_api.authenticate = AsyncMock(side_effect=AnovaOvenAuthError("Invalid"))
        mock_api_class.return_value = mock_api

        result = await hass.config_entries.async_setup(mock_config_entry.entry_id)
        await hass.async_block_till_done()

        assert result is False
        assert mock_config_entry.state is ConfigEntryState.SETUP_ERROR


async def test_setup_entry_connection_error(
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
) -> None:
    """Test setup with connection error."""
    from homeassistant.components.anova_oven.api import AnovaOvenConnectionError

    with patch(
        "homeassistant.components.anova_oven.AnovaOvenApi",
        autospec=True,
    ) as mock_api_class:
        mock_api = MagicMock()
        mock_api.authenticate = AsyncMock()
        mock_api.connect = AsyncMock(
            side_effect=AnovaOvenConnectionError("Connection failed")
        )
        mock_api_class.return_value = mock_api

        await hass.config_entries.async_setup(mock_config_entry.entry_id)
        await hass.async_block_till_done()

        assert mock_config_entry.state is ConfigEntryState.SETUP_RETRY


async def test_setup_entry_no_devices(
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
) -> None:
    """Test setup with no devices found."""
    with patch(
        "homeassistant.components.anova_oven.AnovaOvenApi",
        autospec=True,
    ) as mock_api_class:
        mock_api = MagicMock()
        mock_api.authenticate = AsyncMock()
        mock_api.connect = AsyncMock()
        mock_api.disconnect = AsyncMock()
        mock_api.devices = {}
        mock_api_class.return_value = mock_api

        await hass.config_entries.async_setup(mock_config_entry.entry_id)
        await hass.async_block_till_done()

        assert mock_config_entry.state is ConfigEntryState.SETUP_RETRY


async def test_unload_entry(
    hass: HomeAssistant,
    mock_anova_oven_api: MagicMock,
    mock_config_entry: MockConfigEntry,
) -> None:
    """Test unloading config entry."""
    await hass.config_entries.async_setup(mock_config_entry.entry_id)
    await hass.async_block_till_done()

    assert mock_config_entry.state is ConfigEntryState.LOADED

    await hass.config_entries.async_unload(mock_config_entry.entry_id)
    await hass.async_block_till_done()

    assert mock_config_entry.state is ConfigEntryState.NOT_LOADED
    mock_anova_oven_api.disconnect.assert_called_once()

# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Project Overview

This is a fork of Home Assistant Core used to develop the **Anova Precision Oven** integration. Home Assistant is an open-source home automation platform written in Python 3.12+.

The new integration being developed is in `homeassistant/components/anova_oven/`.

## Common Commands

```bash
# Setup development environment
script/setup

# Run the development server
script/server

# Run linting (ruff + pylint)
script/lint

# Run all tests
pytest tests/

# Run tests for a specific integration
pytest tests/components/anova_oven/

# Run a single test file
pytest tests/components/anova_oven/test_climate.py

# Run a single test
pytest tests/components/anova_oven/test_climate.py::test_function_name -v

# Type checking
mypy homeassistant/components/anova_oven/

# Format code
ruff format homeassistant/components/anova_oven/
ruff check --fix homeassistant/components/anova_oven/

# Validate integration manifests
python -m script.hassfest

# Generate requirements files after modifying manifest.json
python -m script.gen_requirements_all
```

## Architecture

### Integration Structure

Home Assistant integrations follow a standard pattern in `homeassistant/components/{domain}/`:

- `manifest.json` - Integration metadata (domain, name, requirements, iot_class)
- `__init__.py` - Integration setup and unload
- `config_flow.py` - User configuration UI (when `config_flow: true` in manifest)
- `coordinator.py` - DataUpdateCoordinator for polling APIs
- `const.py` - Constants (DOMAIN, platform list, config keys)
- `sensor.py`, `climate.py`, etc. - Platform implementations
- `strings.json` - Translations
- `services.yaml` - Service definitions

### Key Patterns

**DataUpdateCoordinator**: Used for polling cloud APIs. Handles rate limiting and error handling centrally. Entities subscribe to coordinator updates.

**Config Flow**: Two-step process - user enters credentials, then integration validates and stores them. Entry stored in `hass.config_entries`.

**Platforms**: Each platform (sensor, climate, switch, etc.) has an `async_setup_entry` function that creates entities.

### Anova Oven Integration

- Domain: `anova_oven`
- IoT Class: `cloud_polling` (polls Anova cloud API)
- Platforms: climate, sensor
- API URL: `https://oven.anovaculinary.io`

## Code Quality Requirements

- **Python 3.12+** with strict type hints (enforced by mypy)
- **Ruff** for formatting and linting
- **Pylint** with Home Assistant custom plugins in `pylint/plugins/`
- All integrations must pass `hassfest` validation
- Tests required in `tests/components/{domain}/`

## Pull Requests

PRs go against the `dev` branch (not main/master). The pre-commit hooks run automatically and must pass.

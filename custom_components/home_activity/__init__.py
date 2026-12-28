"""Home Activity: encrypted photos of what happened at home, and a page to look at them."""
from __future__ import annotations

from pathlib import Path

from homeassistant.components import frontend, panel_custom
from homeassistant.components.http import StaticPathConfig
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import Platform
from homeassistant.core import HomeAssistant
from homeassistant.helpers import config_validation as cv
from homeassistant.helpers.typing import ConfigType
from homeassistant.loader import async_get_integration

from . import api
from .const import DOMAIN
from .coordinator import Coordinator

CONFIG_SCHEMA = cv.config_entry_only_config_schema(DOMAIN)
PLATFORMS = [Platform.BINARY_SENSOR, Platform.SENSOR, Platform.SWITCH]
PANEL = "home-activity"


async def async_setup(hass: HomeAssistant, _config: ConfigType) -> bool:
    api.async_register(hass)
    version = (await async_get_integration(hass, DOMAIN)).version
    # The version is part of the path: after an update no browser keeps an old part of the page
    hass.data[DOMAIN] = f"/home_activity_page/{version}"
    await hass.http.async_register_static_paths([StaticPathConfig(hass.data[DOMAIN], str(Path(__file__).parent / "frontend"), True)])
    return True


async def async_setup_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    entry.runtime_data = coordinator = Coordinator(hass, entry)
    await coordinator.async_start()
    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    if PANEL not in hass.data.get(frontend.DATA_PANELS, {}):
        await panel_custom.async_register_panel(
            hass, frontend_url_path=PANEL, webcomponent_name="home-activity-page", sidebar_title="Home Activity",
            sidebar_icon="mdi:cctv", module_url=f"{hass.data[DOMAIN]}/page.js", embed_iframe=False, require_admin=False,
        )
    entry.async_on_unload(entry.add_update_listener(_reload))
    return True


async def _reload(hass: HomeAssistant, entry: ConfigEntry) -> None:
    await hass.config_entries.async_reload(entry.entry_id)


async def async_unload_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    if not await hass.config_entries.async_unload_platforms(entry, PLATFORMS):
        return False
    await entry.runtime_data.async_stop()
    frontend.async_remove_panel(hass, PANEL)
    return True

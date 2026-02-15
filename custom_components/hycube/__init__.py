"""
Integrate Hycube with HomeAssistant
"""
import dataclasses
from typing import cast

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant

from .api import HycubeApi
from .config_flow import UserLoginInfo
from .const import DOMAIN
from .coordinator import HycubeDataUpdateCoordinator

async def async_setup(hass, config):
    return True

async def async_setup_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    """Set up Hycube from a config entry."""
    data = cast(UserLoginInfo, cast(object, entry.data))

    api = await HycubeApi.login(
        data["username"],
        data["password"],
        data["plant_id"]
    )

    await api.__aenter__()

    coordinator = HycubeDataUpdateCoordinator(hass, api)
    await coordinator.async_config_entry_first_refresh()

    hass.data.setdefault(DOMAIN, {})
    hass.data[DOMAIN][entry.entry_id] = coordinator

    await hass.config_entries.async_forward_entry_setups(entry, ["sensor"])

    return True


async def async_unload_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    """Unload a config entry."""
    unload_ok = await hass.config_entries.async_unload_platforms(entry, ["sensor"])
    if unload_ok:
        api = cast(HycubeDataUpdateCoordinator, hass.data[DOMAIN].pop(entry.entry_id)).api
        await api.__aexit__(None, None, None)

    return unload_ok
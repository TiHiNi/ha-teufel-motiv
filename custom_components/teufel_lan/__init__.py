"""The Teufel LAN integration."""

from dataclasses import dataclass

from homeassistant.config_entries import ConfigEntry
from homeassistant.const import CONF_HOST, Platform
from homeassistant.core import HomeAssistant

from .api import TeufelApiClient
from .const import CONF_PORT, DEFAULT_PORT
from .coordinator import TeufelDataUpdateCoordinator, load_device_definitions

PLATFORMS: list[Platform] = [
    Platform.BINARY_SENSOR,
    Platform.BUTTON,
    Platform.MEDIA_PLAYER,
    Platform.NUMBER,
    Platform.SENSOR,
    Platform.SWITCH,
]


@dataclass
class TeufelRuntimeData:
    """Runtime data for a Teufel device."""

    api: TeufelApiClient
    coordinator: TeufelDataUpdateCoordinator


async def async_setup_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    """Set up a Teufel LAN config entry."""
    host = entry.data[CONF_HOST]
    port = entry.data.get(CONF_PORT, DEFAULT_PORT)

    api = TeufelApiClient(hass, host=host, port=port)
    coordinator = TeufelDataUpdateCoordinator(
        hass,
        api=api,
        entry=entry,
        device_definitions=load_device_definitions(),
    )
    await coordinator.async_config_entry_first_refresh()
    await coordinator.async_start_event_listener()

    entry.runtime_data = TeufelRuntimeData(api=api, coordinator=coordinator)
    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    return True


async def async_unload_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    """Unload a Teufel LAN config entry."""
    runtime = entry.runtime_data
    if runtime is not None:
        await runtime.coordinator.async_stop_event_listener()

    unloaded = await hass.config_entries.async_unload_platforms(entry, PLATFORMS)
    if unloaded:
        entry.runtime_data = None
    return unloaded

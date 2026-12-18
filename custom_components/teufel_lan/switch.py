"""Switch entities for the Teufel LAN integration."""

from typing import Any

from homeassistant.components.switch import SwitchEntity
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from . import TeufelRuntimeData
from .entity import get_device_info


def _extract_bool(payload: dict[str, Any] | None) -> bool | None:
    if not isinstance(payload, dict):
        return None
    value = payload.get("value")
    if isinstance(value, dict):
        bool_value = value.get("bool_")
        if isinstance(bool_value, bool):
            return bool_value
    return None


class TeufelMuteSwitch(CoordinatorEntity, SwitchEntity):
    """Control device mute."""

    _attr_has_entity_name = True
    _attr_name = "Mute"
    _attr_icon = "mdi:volume-mute"

    def __init__(self, entry: ConfigEntry, runtime: TeufelRuntimeData) -> None:
        """Initialize the mute switch."""
        super().__init__(runtime.coordinator)
        self._api = runtime.api
        self._attr_unique_id = f"{entry.entry_id}_mute"
        self._attr_device_info = get_device_info(entry)

    @property
    def is_on(self) -> bool | None:
        """Return whether the device is muted."""
        return _extract_bool(self.coordinator.data.get("mute"))

    async def async_turn_on(self, **kwargs: Any) -> None:
        """Mute playback."""
        await self._api.async_set_mute(True)
        await self.coordinator.async_request_refresh()

    async def async_turn_off(self, **kwargs: Any) -> None:
        """Unmute playback."""
        await self._api.async_set_mute(False)
        await self.coordinator.async_request_refresh()


class TeufelDynamoreSwitch(CoordinatorEntity, SwitchEntity):
    """Control the Dynamore audio feature."""

    _attr_has_entity_name = True
    _attr_name = "Dynamore"
    _attr_icon = "mdi:speaker-wireless"

    def __init__(self, entry: ConfigEntry, runtime: TeufelRuntimeData) -> None:
        """Initialize the Dynamore switch."""
        super().__init__(runtime.coordinator)
        self._api = runtime.api
        self._attr_unique_id = f"{entry.entry_id}_dynamore"
        self._attr_device_info = get_device_info(entry)

    @property
    def is_on(self) -> bool | None:
        """Return whether Dynamore is enabled."""
        return _extract_bool(self.coordinator.data.get("dynamore"))

    async def async_turn_on(self, **kwargs: Any) -> None:
        """Enable Dynamore."""
        await self._api.async_set_dynamore(True)
        await self.coordinator.async_request_refresh()

    async def async_turn_off(self, **kwargs: Any) -> None:
        """Disable Dynamore."""
        await self._api.async_set_dynamore(False)
        await self.coordinator.async_request_refresh()


class TeufelEcoModeSwitch(CoordinatorEntity, SwitchEntity):
    """Control device eco mode."""

    _attr_has_entity_name = True
    _attr_name = "Eco Mode"
    _attr_icon = "mdi:leaf"

    def __init__(self, entry: ConfigEntry, runtime: TeufelRuntimeData) -> None:
        """Initialize the eco mode switch."""
        super().__init__(runtime.coordinator)
        self._api = runtime.api
        self._attr_unique_id = f"{entry.entry_id}_eco_mode"
        self._attr_device_info = get_device_info(entry)

    @property
    def is_on(self) -> bool | None:
        """Return whether eco mode is enabled."""
        return _extract_bool(self.coordinator.data.get("eco_mode_enabled"))

    async def async_turn_on(self, **kwargs: Any) -> None:
        """Enable eco mode."""
        await self._api.async_set_eco_mode(True)
        await self.coordinator.async_request_refresh()

    async def async_turn_off(self, **kwargs: Any) -> None:
        """Disable eco mode."""
        await self._api.async_set_eco_mode(False)
        await self.coordinator.async_request_refresh()


class TeufelNotificationsSwitch(CoordinatorEntity, SwitchEntity):
    """Control device notifications."""

    _attr_has_entity_name = True
    _attr_name = "Notifications"
    _attr_icon = "mdi:bell-ring"

    def __init__(self, entry: ConfigEntry, runtime: TeufelRuntimeData) -> None:
        """Initialize the notifications switch."""
        super().__init__(runtime.coordinator)
        self._api = runtime.api
        self._attr_unique_id = f"{entry.entry_id}_notifications"
        self._attr_device_info = get_device_info(entry)

    @property
    def is_on(self) -> bool | None:
        """Return whether notifications are enabled."""
        return _extract_bool(self.coordinator.data.get("notifications_enabled"))

    async def async_turn_on(self, **kwargs: Any) -> None:
        """Enable notifications."""
        await self._api.async_set_notifications_enabled(True)
        await self.coordinator.async_request_refresh()

    async def async_turn_off(self, **kwargs: Any) -> None:
        """Disable notifications."""
        await self._api.async_set_notifications_enabled(False)
        await self.coordinator.async_request_refresh()


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Set up Teufel LAN switches."""
    runtime: TeufelRuntimeData = entry.runtime_data
    async_add_entities(
        [
            TeufelMuteSwitch(entry, runtime),
            TeufelDynamoreSwitch(entry, runtime),
            TeufelEcoModeSwitch(entry, runtime),
            TeufelNotificationsSwitch(entry, runtime),
        ]
    )

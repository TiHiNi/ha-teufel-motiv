"""Data update coordinator for the Teufel LAN integration."""

import asyncio
import contextlib as _contextlib
from pathlib import Path
from typing import Any

import yaml

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed

from .api import TeufelApiClient, TeufelApiError, TeufelInvalidPathError
from .const import DOMAIN, UPDATE_INTERVAL

MODEL_NAME_PATH = "settings:/system/modelName"

"""Load and validate the integration's device definitions."""


def load_device_definitions() -> dict[str, Any]:
    """Load and validate the integration's device definitions."""
    definitions_path = Path(__file__).with_name("device_definitions.yaml")
    try:
        with definitions_path.open(encoding="utf-8") as definitions_file:
            definitions = yaml.safe_load(definitions_file)
    except yaml.YAMLError as err:
        raise HomeAssistantError(f"Unable to parse {definitions_path}: {err}") from err

    if not isinstance(definitions, dict) or not isinstance(
        definitions.get("default"), dict
    ):
        raise HomeAssistantError(f"Invalid device definitions in {definitions_path}")
    return definitions


class TeufelDataUpdateCoordinator(DataUpdateCoordinator[dict[str, Any]]):
    """Coordinate updates and events from Teufel LAN devices."""

    def __init__(
        self,
        hass: HomeAssistant,
        api: TeufelApiClient,
        entry: ConfigEntry,
        device_definitions: dict[str, Any],
    ) -> None:
        """Initialize the Teufel data update coordinator."""
        super().__init__(
            hass,
            logger=__import__("logging").getLogger(__name__),
            name=f"{DOMAIN}_{entry.entry_id}",
            update_interval=UPDATE_INTERVAL,
        )
        self.api = api
        self._device_definitions = device_definitions
        self._device_paths: dict[str, dict[str, Any]] = {}
        self._event_task: asyncio.Task[None] | None = None
        self._event_queue_id: str | None = None
        self._event_path_map: dict[str, str] = {}
        self._event_subscriptions: list[dict[str, str]] = []

    def _configure_device_paths(self, model_name: str | None) -> None:
        default = self._device_definitions["default"]
        default_paths = default.get("data_paths")

        device_paths = dict(default_paths)
        if model_name:
            model_key = next(
                (
                    key
                    for key in self._device_definitions
                    if isinstance(key, str) and key.casefold() == model_name.casefold()
                ),
                None,
            )
            if model_key is not None:
                model = self._device_definitions[model_key]
                model_paths = (
                    model.get("data_paths") if isinstance(model, dict) else None
                )
                if not isinstance(model_paths, dict):
                    raise HomeAssistantError(
                        f"Device definitions for {model_key} must include data_paths"
                    )
                device_paths.update(model_paths)

        self._device_paths = {}
        self._event_path_map = {}
        self._event_subscriptions = []
        for path, definition in device_paths.items():
            if not isinstance(path, str) or not isinstance(definition, dict):
                raise HomeAssistantError("Device path definitions must be mappings")
            name = definition.get("name")
            path_type = definition.get("type")
            if not isinstance(name, str) or not isinstance(path_type, str):
                raise HomeAssistantError(f"Invalid definition for device path {path}")
            if definition.get("active", True) is False:
                continue

            self._device_paths[path] = definition
            if path_type == "itemWithValue":
                self._event_path_map[path] = name
            if definition.get("subscriptions") is True:
                self._event_subscriptions.append({"path": path, "type": path_type})

    async def async_start_event_listener(self) -> None:
        """Start the event listener task if it is not already running."""
        if self._event_task is None or self._event_task.done():
            self._event_task = asyncio.create_task(self._event_loop())

    async def async_stop_event_listener(self) -> None:
        """Stop the event listener task if it is running."""
        if self._event_task is not None:
            self._event_task.cancel()

            with _contextlib.suppress(asyncio.CancelledError):
                await self._event_task
            self._event_task = None

    def _apply_event(self, data: dict[str, Any], event: dict[str, Any]) -> bool:
        path = event.get("path")
        key = self._event_path_map.get(path) if isinstance(path, str) else None
        if key is None:
            return False

        item_value = event.get("itemValue")
        if not isinstance(item_value, dict):
            return False

        target = data.get(key)
        if isinstance(target, dict):
            target["value"] = item_value
        else:
            data[key] = {"value": item_value}
        return True

    async def _event_loop(self) -> None:
        while True:
            try:
                if self._event_queue_id is None:
                    self._event_queue_id = await self.api.async_modify_event_queue(
                        self._event_subscriptions
                    )
                    if self._event_queue_id is None:
                        self._event_queue_id = await self.api.async_create_event_queue()
                    if self._event_queue_id is None:
                        await asyncio.sleep(10)
                        continue

                events = await self.api.async_poll_event_queue(
                    self._event_queue_id, timeout=60
                )
                if not events:
                    continue

                current_data = dict(self.data or {})
                changed = False
                for event in events:
                    changed = self._apply_event(current_data, event) or changed

                if changed:
                    self.async_set_updated_data(current_data)
            except asyncio.CancelledError:
                raise
            except Exception as err:  # noqa: BLE001
                self.logger.debug(
                    "Event loop fallback to polling due to error: %s", err
                )
                self._event_queue_id = None
                await asyncio.sleep(10)

    async def _async_get_data(self, path: str) -> Any:
        try:
            return await self.api.async_get_data(path, roles="@all", typ="structure")
        except TeufelInvalidPathError as err:
            self.logger.debug("Skipping unsupported device path %s: %s", path, err)
            return {}

    async def _async_update_data(self) -> dict[str, Any]:
        try:
            model_data = await self._async_get_data(MODEL_NAME_PATH)
            model_value = (
                model_data.get("value", {}) if isinstance(model_data, dict) else {}
            )
            model_name = (
                model_value.get("string_") if isinstance(model_value, dict) else None
            )
            if not isinstance(model_name, str) or not model_name.strip():
                model_name = None

            self._configure_device_paths(model_name)
            data: dict[str, Any] = {}
            for path, definition in self._device_paths.items():
                if definition["type"] != "itemWithValue":
                    continue
                if path == MODEL_NAME_PATH:
                    data[definition["name"]] = model_data
                else:
                    data[definition["name"]] = await self._async_get_data(path)
        except TeufelApiError as err:
            raise UpdateFailed(str(err)) from err
        else:
            return data

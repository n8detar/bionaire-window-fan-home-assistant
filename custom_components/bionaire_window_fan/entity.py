"""Shared base entity."""

import logging
from typing import override

from homeassistant.const import STATE_UNAVAILABLE
from homeassistant.core import Event, EventStateChangedData, callback
from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.entity import Entity
from homeassistant.helpers.event import async_track_state_change_event

from .const import DOMAIN, MODEL, BionaireCommand
from .controller import BionaireController

_LOGGER = logging.getLogger(__name__)


class BionaireEntity(Entity):
    """Entity that sends one learned command through the emitter.

    Infrared's consumer base class is not used because availability here also
    depends on the command being learned.
    """

    _attr_has_entity_name = True
    _attr_should_poll = False

    def __init__(
        self, controller: BionaireController, command: BionaireCommand, suffix: str
    ) -> None:
        """Initialize the entity."""
        self._controller = controller
        self._command = command
        self._emitter_available = True
        entry_id = controller.entry.entry_id
        self._attr_unique_id = f"{entry_id}_{suffix}"
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, entry_id)},
            manufacturer="Bionaire",
            model="BWF0910AR",
            name=MODEL,
        )

    @property
    @override
    def available(self) -> bool:
        """Require a learned command and a reachable emitter."""
        return (
            self._emitter_available
            and self._controller.get_learned(self._command) is not None
        )

    @override
    async def async_added_to_hass(self) -> None:
        """Follow the emitter and newly learned commands."""
        await super().async_added_to_hass()
        emitter = self._controller.emitter_entity_id
        state = self.hass.states.get(emitter)
        self._emitter_available = state is not None and state.state != STATE_UNAVAILABLE
        self.async_on_remove(
            async_track_state_change_event(
                self.hass, [emitter], self._async_emitter_changed
            )
        )
        self.async_on_remove(
            self._controller.async_add_listener(self.async_write_ha_state)
        )

    @callback
    def _async_emitter_changed(self, event: Event[EventStateChangedData]) -> None:
        """Track availability, logging each change once."""
        state = event.data["new_state"]
        available = state is not None and state.state != STATE_UNAVAILABLE
        if available == self._emitter_available:
            return
        _LOGGER.info(
            "Infrared emitter %s used by %s is %s",
            event.data["entity_id"],
            self.entity_id,
            "available" if available else "unavailable",
        )
        self._emitter_available = available
        self.async_write_ha_state()

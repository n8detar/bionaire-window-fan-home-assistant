"""Momentary remote-control buttons."""

from typing import override

from homeassistant.components.button import ButtonEntity
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from .const import AUXILIARY_COMMANDS, COMMAND_KEYS, BionaireCommand
from .controller import BionaireConfigEntry, BionaireController
from .entity import BionaireEntity

PARALLEL_UPDATES = 1


async def async_setup_entry(
    hass: HomeAssistant,
    entry: BionaireConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Set up the four remote-control buttons."""
    async_add_entities(
        BionaireCommandButton(entry.runtime_data, command)
        for command in AUXILIARY_COMMANDS
    )


class BionaireCommandButton(BionaireEntity, ButtonEntity):
    """Replay one learned non-stateful remote command."""

    def __init__(
        self, controller: BionaireController, command: BionaireCommand
    ) -> None:
        """Initialize a command button."""
        super().__init__(controller, command, command.value)
        self._attr_translation_key = COMMAND_KEYS[command]

    @override
    async def async_press(self) -> None:
        """Replay this learned command."""
        await self._controller.async_send(self._command, self._context)

"""Privacy-safe diagnostics for the Bionaire Window Fan integration."""

from typing import Any

from homeassistant.core import HomeAssistant

from .const import MODEL, BionaireCommand
from .controller import BionaireConfigEntry, entry_entity_ids


async def async_get_config_entry_diagnostics(
    hass: HomeAssistant, entry: BionaireConfigEntry
) -> dict[str, Any]:
    """Return an explicit allowlist without learned infrared payloads."""
    controller = entry.runtime_data
    return {
        "model": MODEL,
        **entry_entity_ids(hass, entry),
        "learned_commands": sorted(
            command.value
            for command in BionaireCommand
            if controller.get_learned(command) is not None
        ),
    }

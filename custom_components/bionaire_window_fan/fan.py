"""Assumed-state fan entity for the toggle-only power command."""

from dataclasses import asdict, dataclass
from typing import Any, override

from homeassistant.components.fan import FanEntity, FanEntityFeature
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback
from homeassistant.helpers.restore_state import ExtraStoredData, RestoreEntity

from .const import BionaireCommand
from .controller import BionaireConfigEntry, BionaireController
from .entity import BionaireEntity

# Actions are serialized so two calls cannot both send the toggle.
PARALLEL_UPDATES = 1


async def async_setup_entry(
    hass: HomeAssistant,
    entry: BionaireConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Set up the fan."""
    async_add_entities([BionaireFan(entry.runtime_data)])


@dataclass
class AssumedPower(ExtraStoredData):
    """Restored power belief, kept even while the entity is unavailable."""

    is_on: bool

    @override
    def as_dict(self) -> dict[str, Any]:
        """Return a JSON-compatible representation."""
        return asdict(self)


class BionaireFan(BionaireEntity, FanEntity, RestoreEntity):
    """A power-toggle fan that stores only its assumed on/off belief."""

    _attr_assumed_state = True
    _attr_name = None
    _attr_supported_features = FanEntityFeature.TURN_ON | FanEntityFeature.TURN_OFF
    _attr_translation_key = "fan"

    def __init__(self, controller: BionaireController) -> None:
        """Initialize the fan as believed off."""
        super().__init__(controller, BionaireCommand.POWER_FAN, "fan")
        self._assumed_on = False

    @property
    @override
    def is_on(self) -> bool:
        """Return the assumed power state."""
        return self._assumed_on

    @property
    @override
    def extra_restore_state_data(self) -> AssumedPower:
        """Return the belief to persist."""
        return AssumedPower(self._assumed_on)

    @override
    async def async_added_to_hass(self) -> None:
        """Restore the last assumed power state."""
        await super().async_added_to_hass()
        if (data := await self.async_get_last_extra_data()) is not None:
            self._assumed_on = data.as_dict().get("is_on") is True

    @override
    async def async_turn_on(
        self,
        percentage: int | None = None,
        preset_mode: str | None = None,
        **kwargs: Any,
    ) -> None:
        """Send the toggle only when believed off."""
        await self._async_set_power(on=True)

    @override
    async def async_turn_off(self, **kwargs: Any) -> None:
        """Send the toggle only when believed on."""
        await self._async_set_power(on=False)

    async def async_set_assumed_state(self, *, is_on: bool) -> None:
        """Correct the belief without sending infrared."""
        self._assumed_on = is_on
        self.async_write_ha_state()

    async def _async_set_power(self, *, on: bool) -> None:
        if self._assumed_on is on:
            return
        await self._controller.async_send(self._command, self._context)
        self._assumed_on = on
        self.async_write_ha_state()

"""Native infrared controller for one configured Bionaire fan."""

from collections.abc import Callable, Mapping

from homeassistant.components import button
from homeassistant.components.infrared import (
    InfraredReceivedSignal,
    async_send_command,
    async_subscribe_receiver,
)
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import ATTR_ENTITY_ID, STATE_UNAVAILABLE
from homeassistant.core import CALLBACK_TYPE, Context, HomeAssistant, callback
from homeassistant.exceptions import HomeAssistantError, ServiceValidationError
from homeassistant.helpers import entity_registry as er

from .const import (
    CONF_EMITTER_ENTITY_ID,
    CONF_LEARN_BUTTON_ENTITY_ID,
    CONF_RECEIVER_ENTITY_ID,
    DOMAIN,
    LEARNING_TIMEOUT_SECONDS,
    OPTION_COMMANDS,
    BionaireCommand,
)
from .model import LearnedCommand, RawLearnedCommand
from .runtime import IrRuntime, SignalHandler

type BionaireConfigEntry = ConfigEntry[BionaireController]


def resolve_entity_id(hass: HomeAssistant, entry: ConfigEntry, key: str) -> str | None:
    """Return the current entity ID for a stored entity registry ID."""
    return er.async_resolve_entity_id(er.async_get(hass), entry.data[key])


class BionaireController:
    """Route learning and replay through Home Assistant's native IR APIs."""

    def __init__(
        self,
        hass: HomeAssistant,
        entry: BionaireConfigEntry,
        emitter_entity_id: str,
        receiver_entity_id: str,
    ) -> None:
        """Initialize a controller for a config entry."""
        self.hass = hass
        self.entry = entry
        self.emitter_entity_id = emitter_entity_id
        self.receiver_entity_id = receiver_entity_id
        self._listeners: list[CALLBACK_TYPE] = []
        self._learning = IrRuntime(
            press_learn=self._async_press_learn,
            subscribe=self._subscribe,
            persist=self._persist_command,
            timeout=LEARNING_TIMEOUT_SECONDS,
        )

    @callback
    def async_add_listener(self, listener: CALLBACK_TYPE) -> Callable[[], None]:
        """Call the listener whenever a command is learned."""
        self._listeners.append(listener)

        @callback
        def remove() -> None:
            self._listeners.remove(listener)

        return remove

    @callback
    def async_stop(self) -> None:
        """Cancel any pending learning transaction."""
        self._learning.cancel()

    async def async_learn(self, command: BionaireCommand) -> None:
        """Learn one named remote command."""
        await self._learning.async_learn(command)

    async def async_send(
        self, command: BionaireCommand, context: Context | None = None
    ) -> None:
        """Replay one learned command through the native emitter."""
        if (learned := self.get_learned(command)) is None:
            raise ServiceValidationError(
                translation_domain=DOMAIN,
                translation_key="not_learned",
                translation_placeholders={"command": command.value},
            )
        state = self.hass.states.get(self.emitter_entity_id)
        if state is None or state.state == STATE_UNAVAILABLE:
            raise HomeAssistantError(
                translation_domain=DOMAIN,
                translation_key="entity_unavailable",
                translation_placeholders={"entity_id": self.emitter_entity_id},
            )
        await async_send_command(
            self.hass,
            self.emitter_entity_id,
            RawLearnedCommand(learned),
            context=context,
        )

    def get_learned(self, command: BionaireCommand) -> LearnedCommand | None:
        """Return validated stored data for a command, if present."""
        commands = self.entry.options.get(OPTION_COMMANDS)
        if not isinstance(commands, Mapping):
            return None
        try:
            return LearnedCommand.from_storage(commands.get(command.value))
        except ValueError:
            return None

    def _subscribe(self, handler: SignalHandler) -> CALLBACK_TYPE:
        """Listen to the receiver for the duration of one transaction."""

        @callback
        def handle(signal: InfraredReceivedSignal) -> None:
            handler(signal.timings, signal.modulation)

        return async_subscribe_receiver(self.hass, self.receiver_entity_id, handle)

    async def _async_press_learn(self) -> None:
        """Put the configured infrared device into learn mode."""
        entity_id = resolve_entity_id(
            self.hass, self.entry, CONF_LEARN_BUTTON_ENTITY_ID
        )
        for required in (entity_id, self.receiver_entity_id):
            state = self.hass.states.get(required) if required else None
            if state is None or state.state == STATE_UNAVAILABLE:
                raise HomeAssistantError(
                    translation_domain=DOMAIN,
                    translation_key="entity_unavailable",
                    translation_placeholders={
                        "entity_id": required or CONF_LEARN_BUTTON_ENTITY_ID
                    },
                )
        await self.hass.services.async_call(
            button.DOMAIN,
            button.SERVICE_PRESS,
            {ATTR_ENTITY_ID: entity_id},
            blocking=True,
        )

    @callback
    def _persist_command(
        self, command: BionaireCommand, learned: LearnedCommand
    ) -> None:
        """Merge one learned capture into config-entry options."""
        commands = dict(self.entry.options.get(OPTION_COMMANDS, {}))
        commands[command.value] = learned.to_storage()
        self.hass.config_entries.async_update_entry(
            self.entry,
            options={**self.entry.options, OPTION_COMMANDS: commands},
        )
        for listener in list(self._listeners):
            listener()


def entry_entity_ids(hass: HomeAssistant, entry: ConfigEntry) -> dict[str, str | None]:
    """Return the current entity IDs of all configured entities."""
    return {
        key: resolve_entity_id(hass, entry, key)
        for key in (
            CONF_EMITTER_ENTITY_ID,
            CONF_RECEIVER_ENTITY_ID,
            CONF_LEARN_BUTTON_ENTITY_ID,
        )
    }

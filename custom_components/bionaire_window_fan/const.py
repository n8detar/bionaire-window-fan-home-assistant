"""Constants for the Bionaire Window Fan integration."""

from enum import StrEnum

from homeassistant.const import Platform

DOMAIN = "bionaire_window_fan"
MODEL = "Bionaire BWF0910AR"
PLATFORMS = [Platform.BUTTON, Platform.FAN]
CONF_EMITTER_ENTITY_ID = "emitter_entity_id"
CONF_RECEIVER_ENTITY_ID = "receiver_entity_id"
CONF_LEARN_BUTTON_ENTITY_ID = "learn_button_entity_id"
OPTION_COMMANDS = "commands"
SERVICE_LEARN_COMMAND = "learn_command"
SERVICE_SEND_COMMAND = "send_command"
SERVICE_SET_ASSUMED_STATE = "set_assumed_state"
ATTR_COMMAND = "command"
ATTR_CONFIG_ENTRY_ID = "config_entry_id"
ATTR_IS_ON = "is_on"
LEARNING_TIMEOUT_SECONDS = 30.0
# Demodulating receivers often report no carrier; consumer IR remotes use 38 kHz.
DEFAULT_MODULATION = 38000


class BionaireCommand(StrEnum):
    """Names printed on the BWF0910AR remote."""

    POWER_FAN = "powerFan"
    TEMPERATURE_UP = "temperatureUp"
    TEMPERATURE_DOWN = "temperatureDown"
    MODE = "mode"
    AIR_FLOW = "airFlow"


# Translation keys and select values must be lower snake case.
COMMAND_KEYS = {
    BionaireCommand.POWER_FAN: "power_fan",
    BionaireCommand.TEMPERATURE_UP: "temperature_up",
    BionaireCommand.TEMPERATURE_DOWN: "temperature_down",
    BionaireCommand.MODE: "mode",
    BionaireCommand.AIR_FLOW: "air_flow",
}

AUXILIARY_COMMANDS = (
    BionaireCommand.TEMPERATURE_UP,
    BionaireCommand.TEMPERATURE_DOWN,
    BionaireCommand.MODE,
    BionaireCommand.AIR_FLOW,
)

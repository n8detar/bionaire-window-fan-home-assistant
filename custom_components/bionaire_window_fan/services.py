"""Actions of the Bionaire Window Fan integration."""

import probatio
from homeassistant.components.fan import DOMAIN as FAN_DOMAIN
from homeassistant.core import HomeAssistant, ServiceCall, callback
from homeassistant.exceptions import HomeAssistantError, ServiceValidationError
from homeassistant.helpers import config_validation as cv, service

from .const import (
    ATTR_COMMAND,
    ATTR_CONFIG_ENTRY_ID,
    ATTR_IS_ON,
    COMMAND_KEYS,
    DOMAIN,
    SERVICE_LEARN_COMMAND,
    SERVICE_SEND_COMMAND,
    SERVICE_SET_ASSUMED_STATE,
)
from .controller import BionaireConfigEntry, BionaireController
from .runtime import (
    InvalidCaptureError,
    LearningCancelledError,
    LearningError,
    LearningInProgressError,
    LearningTimeoutError,
)

_COMMANDS_BY_KEY = {key: command for command, key in COMMAND_KEYS.items()}

SERVICE_SCHEMA = probatio.Schema(
    {
        probatio.Required(ATTR_CONFIG_ENTRY_ID): cv.string,
        probatio.Required(ATTR_COMMAND): probatio.In(list(_COMMANDS_BY_KEY)),
    }
)

_LEARNING_ERRORS: dict[type[LearningError], str] = {
    LearningInProgressError: "learning_in_progress",
    LearningTimeoutError: "learning_timeout",
    InvalidCaptureError: "invalid_capture",
    LearningCancelledError: "learning_cancelled",
}


def _controller(call: ServiceCall) -> BionaireController:
    """Return the controller of the loaded entry named in the call."""
    entry: BionaireConfigEntry = service.async_get_config_entry(
        call.hass, DOMAIN, call.data[ATTR_CONFIG_ENTRY_ID]
    )
    return entry.runtime_data


async def _async_learn(call: ServiceCall) -> None:
    """Learn one remote command."""
    command = _COMMANDS_BY_KEY[call.data[ATTR_COMMAND]]
    try:
        await _controller(call).async_learn(command)
    except LearningError as err:
        error = (
            ServiceValidationError
            if isinstance(err, LearningInProgressError)
            else HomeAssistantError
        )
        raise error(
            translation_domain=DOMAIN,
            translation_key=_LEARNING_ERRORS[type(err)],
        ) from err


async def _async_send(call: ServiceCall) -> None:
    """Replay one learned command."""
    command = _COMMANDS_BY_KEY[call.data[ATTR_COMMAND]]
    await _controller(call).async_send(command, call.context)


@callback
def async_setup_services(hass: HomeAssistant) -> None:
    """Register the actions once, independent of config entries."""
    hass.services.async_register(
        DOMAIN, SERVICE_LEARN_COMMAND, _async_learn, schema=SERVICE_SCHEMA
    )
    hass.services.async_register(
        DOMAIN, SERVICE_SEND_COMMAND, _async_send, schema=SERVICE_SCHEMA
    )
    service.async_register_platform_entity_service(
        hass,
        DOMAIN,
        SERVICE_SET_ASSUMED_STATE,
        entity_domain=FAN_DOMAIN,
        schema={probatio.Required(ATTR_IS_ON): cv.boolean},
        func="async_set_assumed_state",
    )

"""Config flow for the Bionaire Window Fan integration."""

from collections.abc import Mapping
from typing import Any, override

import probatio
from homeassistant.components.infrared import (
    InfraredDeviceClass,
    async_get_emitters,
    async_get_receivers,
)
from homeassistant.config_entries import ConfigFlow, ConfigFlowResult
from homeassistant.const import STATE_UNAVAILABLE
from homeassistant.helpers import entity_registry as er, selector

from .const import (
    CONF_EMITTER_ENTITY_ID,
    CONF_LEARN_BUTTON_ENTITY_ID,
    CONF_RECEIVER_ENTITY_ID,
    DOMAIN,
    MODEL,
)
from .controller import entry_entity_ids

DATA_SCHEMA = probatio.Schema(
    {
        probatio.Required(CONF_EMITTER_ENTITY_ID): selector.EntitySelector(
            selector.EntitySelectorConfig(
                domain="infrared", device_class=InfraredDeviceClass.EMITTER
            )
        ),
        probatio.Required(CONF_RECEIVER_ENTITY_ID): selector.EntitySelector(
            selector.EntitySelectorConfig(
                domain="infrared", device_class=InfraredDeviceClass.RECEIVER
            )
        ),
        probatio.Required(CONF_LEARN_BUTTON_ENTITY_ID): selector.EntitySelector(
            selector.EntitySelectorConfig(domain="button")
        ),
    }
)


class BionaireWindowFanConfigFlow(ConfigFlow, domain=DOMAIN):
    """Choose the infrared entities used by the fan."""

    VERSION = 1

    @override
    async def async_step_user(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Set up a new fan."""
        errors: dict[str, str] = {}
        if user_input is not None:
            data, errors = self._validate(user_input)
            if not errors:
                await self.async_set_unique_id(data[CONF_EMITTER_ENTITY_ID])
                self._abort_if_unique_id_configured()
                return self.async_create_entry(title=MODEL, data=data)
        return self.async_show_form(
            step_id="user",
            data_schema=self.add_suggested_values_to_schema(DATA_SCHEMA, user_input),
            errors=errors,
        )

    async def async_step_reconfigure(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Change the infrared entities of a fan, keeping learned commands."""
        entry = self._get_reconfigure_entry()
        errors: dict[str, str] = {}
        if user_input is not None:
            data, errors = self._validate(user_input)
            if not errors:
                unique_id = data[CONF_EMITTER_ENTITY_ID]
                if any(
                    other.unique_id == unique_id and other.entry_id != entry.entry_id
                    for other in self._async_current_entries()
                ):
                    return self.async_abort(reason="already_configured")
                return self.async_update_reload_and_abort(
                    entry, unique_id=unique_id, data=data
                )
        suggested: Mapping[str, Any] = user_input or {
            key: value
            for key, value in entry_entity_ids(self.hass, entry).items()
            if value
        }
        return self.async_show_form(
            step_id="reconfigure",
            data_schema=self.add_suggested_values_to_schema(DATA_SCHEMA, suggested),
            errors=errors,
        )

    def _validate(
        self, user_input: dict[str, Any]
    ) -> tuple[dict[str, str], dict[str, str]]:
        """Check the entities are usable and convert them to registry IDs."""
        registry = er.async_get(self.hass)
        allowed = {
            CONF_EMITTER_ENTITY_ID: async_get_emitters(self.hass),
            CONF_RECEIVER_ENTITY_ID: async_get_receivers(self.hass),
        }
        data: dict[str, str] = {}
        errors: dict[str, str] = {}
        for key in (
            CONF_EMITTER_ENTITY_ID,
            CONF_RECEIVER_ENTITY_ID,
            CONF_LEARN_BUTTON_ENTITY_ID,
        ):
            entity_id = er.async_resolve_entity_id(registry, user_input[key])
            registry_entry = registry.async_get(entity_id) if entity_id else None
            if (
                registry_entry is None
                or (key == CONF_LEARN_BUTTON_ENTITY_ID)
                != (registry_entry.domain == "button")
                or (key in allowed and registry_entry.entity_id not in allowed[key])
            ):
                errors[key] = "entity_not_found"
                continue
            state = self.hass.states.get(registry_entry.entity_id)
            if state is None or state.state == STATE_UNAVAILABLE:
                errors[key] = "entity_unavailable"
                continue
            data[key] = registry_entry.id
        return data, errors

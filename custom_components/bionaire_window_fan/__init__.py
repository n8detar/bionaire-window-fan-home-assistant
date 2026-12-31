"""Bionaire BWF0910AR native infrared integration."""

from homeassistant.components.infrared import async_get_emitters, async_get_receivers
from homeassistant.core import Event, HomeAssistant, callback
from homeassistant.exceptions import ConfigEntryNotReady
from homeassistant.helpers import (
    config_validation as cv,
    entity_registry as er,
    issue_registry as ir,
)
from homeassistant.helpers.event import async_track_entity_registry_updated_event
from homeassistant.helpers.typing import ConfigType

from .const import CONF_EMITTER_ENTITY_ID, CONF_RECEIVER_ENTITY_ID, DOMAIN, PLATFORMS
from .controller import BionaireConfigEntry, BionaireController, entry_entity_ids
from .services import async_setup_services

CONFIG_SCHEMA = cv.config_entry_only_config_schema(DOMAIN)


async def async_setup(hass: HomeAssistant, config: ConfigType) -> bool:
    """Register the integration actions."""
    async_setup_services(hass)
    return True


async def async_setup_entry(hass: HomeAssistant, entry: BionaireConfigEntry) -> bool:
    """Set up one fan once its infrared entities exist."""
    entity_ids = entry_entity_ids(hass, entry)
    issue_id = f"missing_entity_{entry.entry_id}"
    if None in entity_ids.values():
        ir.async_create_issue(
            hass,
            DOMAIN,
            issue_id,
            is_fixable=False,
            severity=ir.IssueSeverity.ERROR,
            translation_key="missing_entity",
            translation_placeholders={"name": entry.title},
        )
        raise ConfigEntryNotReady(
            translation_domain=DOMAIN, translation_key="entity_removed"
        )
    ir.async_delete_issue(hass, DOMAIN, issue_id)

    emitter = entity_ids[CONF_EMITTER_ENTITY_ID]
    receiver = entity_ids[CONF_RECEIVER_ENTITY_ID]
    if emitter not in async_get_emitters(hass) or receiver not in async_get_receivers(
        hass
    ):
        raise ConfigEntryNotReady(
            translation_domain=DOMAIN, translation_key="infrared_not_ready"
        )
    assert emitter is not None  # noqa: S101 - checked above
    assert receiver is not None  # noqa: S101 - checked above

    entry.runtime_data = BionaireController(hass, entry, emitter, receiver)

    @callback
    def registry_updated(event: Event[er.EventEntityRegistryUpdatedData]) -> None:
        """Reload when a configured entity is renamed or removed."""
        data = event.data
        if data["action"] == "remove" or (
            data["action"] == "update" and "entity_id" in data["changes"]
        ):
            hass.config_entries.async_schedule_reload(entry.entry_id)

    entry.async_on_unload(
        async_track_entity_registry_updated_event(
            hass, [e for e in entity_ids.values() if e], registry_updated
        )
    )
    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    return True


async def async_unload_entry(hass: HomeAssistant, entry: BionaireConfigEntry) -> bool:
    """Unload one entry."""
    if unloaded := await hass.config_entries.async_unload_platforms(entry, PLATFORMS):
        entry.runtime_data.async_stop()
    return unloaded


async def async_remove_entry(hass: HomeAssistant, entry: BionaireConfigEntry) -> None:
    """Delete any repair issue of a removed entry."""
    ir.async_delete_issue(hass, DOMAIN, f"missing_entity_{entry.entry_id}")

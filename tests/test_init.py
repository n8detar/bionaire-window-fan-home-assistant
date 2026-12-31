"""Setup, unload, repairs and diagnostics."""

from homeassistant.config_entries import ConfigEntryState
from homeassistant.core import HomeAssistant
from homeassistant.helpers import entity_registry as er, issue_registry as ir
from homeassistant.setup import async_setup_component
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.bionaire_window_fan.const import DOMAIN
from custom_components.bionaire_window_fan.diagnostics import (
    async_get_config_entry_diagnostics,
)

from .conftest import Hardware


async def test_actions_exist_without_entries(hass: HomeAssistant) -> None:
    assert await async_setup_component(hass, DOMAIN, {})
    for name in ("learn_command", "send_command", "set_assumed_state"):
        assert hass.services.has_service(DOMAIN, name)


async def test_unload(hass: HomeAssistant, entry: MockConfigEntry) -> None:
    assert await hass.config_entries.async_unload(entry.entry_id)
    assert entry.state is ConfigEntryState.NOT_LOADED
    assert hass.services.has_service(DOMAIN, "send_command")


async def test_retry_until_infrared_ready(
    hass: HomeAssistant, hardware: Hardware
) -> None:
    data = hardware.data
    await hardware.receiver.async_remove()
    config_entry = MockConfigEntry(domain=DOMAIN, data=data)
    config_entry.add_to_hass(hass)
    await hass.config_entries.async_setup(config_entry.entry_id)
    assert config_entry.state is ConfigEntryState.SETUP_RETRY


async def test_removed_entity_raises_repair(
    hass: HomeAssistant, hardware: Hardware, entry: MockConfigEntry
) -> None:
    issue_id = f"missing_entity_{entry.entry_id}"
    er.async_get(hass).async_remove(hardware.button.entity_id)
    await hass.async_block_till_done()
    assert entry.state is ConfigEntryState.SETUP_RETRY
    assert ir.async_get(hass).async_get_issue(DOMAIN, issue_id)

    await hass.config_entries.async_remove(entry.entry_id)
    assert not ir.async_get(hass).async_get_issue(DOMAIN, issue_id)


async def test_renamed_entity_is_followed(
    hass: HomeAssistant, hardware: Hardware, entry: MockConfigEntry
) -> None:
    er.async_get(hass).async_update_entity(
        hardware.emitter.entity_id, new_entity_id="infrared.renamed"
    )
    await hass.async_block_till_done()
    assert entry.state is ConfigEntryState.LOADED
    assert entry.runtime_data.emitter_entity_id == "infrared.renamed"


async def test_diagnostics_has_no_timings(
    hass: HomeAssistant, hardware: Hardware, entry: MockConfigEntry
) -> None:
    result = await async_get_config_entry_diagnostics(hass, entry)
    assert result["learned_commands"] == ["mode", "powerFan"]
    assert result["emitter_entity_id"] == hardware.emitter.entity_id
    assert "timings" not in repr(result)
    assert "9000" not in repr(result)

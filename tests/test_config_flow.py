"""Config and reconfigure flow."""

import pytest
from homeassistant.config_entries import SOURCE_USER
from homeassistant.core import HomeAssistant
from homeassistant.data_entry_flow import FlowResultType
from homeassistant.helpers import entity_registry as er
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.bionaire_window_fan.const import DOMAIN

from .conftest import Emitter, Hardware


async def _start(hass: HomeAssistant) -> str:
    result = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": SOURCE_USER}
    )
    assert result["type"] is FlowResultType.FORM
    assert not result["errors"]
    return result["flow_id"]


async def test_user_flow_and_duplicate(hass: HomeAssistant, hardware: Hardware) -> None:
    result = await hass.config_entries.flow.async_configure(
        await _start(hass), hardware.user_input
    )
    await hass.async_block_till_done()
    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert result["data"] == hardware.data
    assert result["result"].unique_id == hardware.data["emitter_entity_id"]

    result = await hass.config_entries.flow.async_configure(
        await _start(hass), hardware.user_input
    )
    assert result["type"] is FlowResultType.ABORT
    assert result["reason"] == "already_configured"


@pytest.mark.parametrize(
    ("key", "value"),
    [
        ("emitter_entity_id", "infrared.nope"),
        ("emitter_entity_id", "receiver"),
        ("receiver_entity_id", "emitter"),
        ("learn_button_entity_id", "button.nope"),
    ],
)
async def test_wrong_entity_then_recover(
    hass: HomeAssistant, hardware: Hardware, key: str, value: str
) -> None:
    others = {
        "emitter": hardware.emitter.entity_id,
        "receiver": hardware.receiver.entity_id,
    }
    flow_id = await _start(hass)
    result = await hass.config_entries.flow.async_configure(
        flow_id, {**hardware.user_input, key: others.get(value, value)}
    )
    assert result["errors"] == {key: "entity_not_found"}
    result = await hass.config_entries.flow.async_configure(
        flow_id, hardware.user_input
    )
    assert result["type"] is FlowResultType.CREATE_ENTRY


async def test_unavailable_entity(hass: HomeAssistant, hardware: Hardware) -> None:
    hardware.set_available(hardware.emitter, False)
    result = await hass.config_entries.flow.async_configure(
        await _start(hass), hardware.user_input
    )
    assert result["errors"] == {"emitter_entity_id": "entity_unavailable"}


async def test_reconfigure_keeps_commands(
    hass: HomeAssistant, hardware: Hardware, entry: MockConfigEntry
) -> None:
    other = Emitter()
    other._attr_unique_id = "other"
    other._attr_name = "Other"
    await hass.data["infrared"].async_add_entities([other])
    options = dict(entry.options)

    result = await entry.start_reconfigure_flow(hass)
    assert result["step_id"] == "reconfigure"
    hardware.set_available(hardware.receiver, False)
    wanted = {**hardware.user_input, "emitter_entity_id": other.entity_id}
    result = await hass.config_entries.flow.async_configure(result["flow_id"], wanted)
    assert result["errors"] == {"receiver_entity_id": "entity_unavailable"}
    hardware.set_available(hardware.receiver, True)
    result = await hass.config_entries.flow.async_configure(result["flow_id"], wanted)
    await hass.async_block_till_done()

    assert result["reason"] == "reconfigure_successful"
    new_id = er.async_get(hass).async_get(other.entity_id).id
    assert entry.data["emitter_entity_id"] == new_id
    assert entry.unique_id == new_id
    assert dict(entry.options) == options


async def test_reconfigure_to_taken_emitter(
    hass: HomeAssistant, hardware: Hardware, entry: MockConfigEntry
) -> None:
    second = MockConfigEntry(domain=DOMAIN, data=hardware.data, unique_id="second")
    second.add_to_hass(hass)
    result = await second.start_reconfigure_flow(hass)
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], hardware.user_input
    )
    assert result["reason"] == "already_configured"
    assert second.unique_id == "second"

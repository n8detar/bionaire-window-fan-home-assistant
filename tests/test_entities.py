"""Fan and button behaviour."""

import logging

import pytest
from homeassistant.core import HomeAssistant, State
from homeassistant.exceptions import HomeAssistantError, ServiceValidationError
from homeassistant.helpers import restore_state
from homeassistant.util import dt as dt_util
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.bionaire_window_fan.const import DOMAIN

from .conftest import SIGNAL, Hardware, entity_id, stored


async def _call(
    hass: HomeAssistant, domain: str, action: str, target: str, **data: object
) -> None:
    await hass.services.async_call(
        domain, action, {"entity_id": target, **data}, blocking=True
    )


async def test_fan_toggles_only_on_transition(
    hass: HomeAssistant, hardware: Hardware, entry: MockConfigEntry
) -> None:
    fan = entity_id(hass, entry, "fan", "fan")
    assert hass.states.get(fan).state == "off"
    assert hass.states.get(fan).attributes["assumed_state"]
    await _call(hass, "fan", "turn_off", fan)
    assert hardware.emitter.sent == []
    await _call(hass, "fan", "turn_on", fan)
    await _call(hass, "fan", "turn_on", fan)
    assert hardware.emitter.sent == [SIGNAL]
    await _call(hass, "fan", "turn_off", fan)
    assert hardware.emitter.sent == [SIGNAL, SIGNAL]
    assert hass.states.get(fan).state == "off"


async def test_correct_assumed_state_sends_nothing(
    hass: HomeAssistant, hardware: Hardware, entry: MockConfigEntry
) -> None:
    fan = entity_id(hass, entry, "fan", "fan")
    await _call(hass, DOMAIN, "set_assumed_state", fan, is_on=True)
    assert hass.states.get(fan).state == "on"
    assert hardware.emitter.sent == []


@pytest.mark.parametrize("is_on", [True, False])
async def test_restore(hass: HomeAssistant, hardware: Hardware, is_on: bool) -> None:
    # PHCC's restore mocks predate the 2026.12 storage layout.
    state = State("fan.bionaire_bwf0910ar", "unavailable")
    restore_state.async_get(hass)._async_load_stored_states(
        [
            {
                "state": state.as_dict(),
                "extra_data": {"is_on": is_on},
                "last_seen": dt_util.utcnow().isoformat(),
            }
        ]
    )
    config_entry = MockConfigEntry(
        domain=DOMAIN, data=hardware.data, options=stored("powerFan")
    )
    config_entry.add_to_hass(hass)
    await hass.config_entries.async_setup(config_entry.entry_id)
    await hass.async_block_till_done()
    assert hass.states.get("fan.bionaire_bwf0910ar").state == ("on" if is_on else "off")


async def test_button_press(
    hass: HomeAssistant, hardware: Hardware, entry: MockConfigEntry
) -> None:
    mode = entity_id(hass, entry, "button", "mode")
    await _call(hass, "button", "press", mode)
    assert hardware.emitter.sent == [SIGNAL]
    air = entity_id(hass, entry, "button", "airFlow")
    assert hass.states.get(air).state == "unavailable"


@pytest.mark.parametrize(
    "options",
    [
        {},
        {"commands": "junk"},
        {"commands": {"mode": {"timings": [1, 1]}}},
        {"commands": {"mode": 1}},
    ],
)
async def test_bad_storage_means_unavailable(
    hass: HomeAssistant, entry: MockConfigEntry
) -> None:
    mode = entity_id(hass, entry, "button", "mode")
    assert hass.states.get(mode).state == "unavailable"


async def test_follows_emitter_availability(
    hass: HomeAssistant,
    hardware: Hardware,
    entry: MockConfigEntry,
    caplog: pytest.LogCaptureFixture,
) -> None:
    caplog.set_level(logging.INFO)
    ids = [
        entity_id(hass, entry, "fan", "fan"),
        entity_id(hass, entry, "button", "mode"),
    ]
    hardware.set_available(hardware.emitter, False)
    hardware.emitter.async_write_ha_state()
    await hass.async_block_till_done()
    assert [hass.states.get(i).state for i in ids] == ["unavailable"] * 2
    with pytest.raises(HomeAssistantError, match="is unavailable"):
        await hass.services.async_call(
            DOMAIN,
            "send_command",
            {"config_entry_id": entry.entry_id, "command": "mode"},
            blocking=True,
        )
    hardware.set_available(hardware.emitter, True)
    hardware.emitter.async_write_ha_state()
    await hass.async_block_till_done()
    assert "unavailable" not in [hass.states.get(i).state for i in ids]
    for i in ids:
        assert caplog.text.count(f"used by {i} is unavailable") == 1
        assert caplog.text.count(f"used by {i} is available") == 1


async def test_send_unlearned(hass: HomeAssistant, entry: MockConfigEntry) -> None:
    with pytest.raises(ServiceValidationError, match="not been learned"):
        await hass.services.async_call(
            DOMAIN,
            "send_command",
            {"config_entry_id": entry.entry_id, "command": "air_flow"},
            blocking=True,
        )

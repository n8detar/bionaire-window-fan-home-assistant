"""Learning through the real actions."""

import asyncio
from unittest.mock import patch

import pytest
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import HomeAssistantError, ServiceValidationError
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.bionaire_window_fan.const import DOMAIN

from .conftest import SIGNAL, Hardware, entity_id


def _learn(
    hass: HomeAssistant, entry: MockConfigEntry, command: str
) -> asyncio.Task[None]:
    return hass.async_create_task(
        hass.services.async_call(
            DOMAIN,
            "learn_command",
            {"config_entry_id": entry.entry_id, "command": command},
            blocking=True,
        )
    )


async def _armed() -> None:
    for _ in range(10):
        await asyncio.sleep(0)


async def test_learn_makes_button_available(
    hass: HomeAssistant, hardware: Hardware, entry: MockConfigEntry
) -> None:
    air = entity_id(hass, entry, "button", "airFlow")
    task = _learn(hass, entry, "air_flow")
    await _armed()
    hardware.receiver.receive()
    hardware.receiver.receive([1, -1])
    await task
    assert hardware.button.presses == 1
    assert entry.options["commands"]["airFlow"] == {
        "timings": SIGNAL,
        "modulation": 38000,
    }
    assert "mode" in entry.options["commands"]
    assert hass.states.get(air).state == "unknown"


async def test_only_one_at_a_time(
    hass: HomeAssistant, hardware: Hardware, entry: MockConfigEntry
) -> None:
    task = _learn(hass, entry, "air_flow")
    await _armed()
    with pytest.raises(ServiceValidationError, match="already being learned"):
        await _learn(hass, entry, "mode")
    hardware.receiver.receive()
    await task


async def test_late_signal_after_timeout_is_not_stored(
    hass: HomeAssistant, hardware: Hardware, entry: MockConfigEntry
) -> None:
    before = dict(entry.options["commands"])
    with (
        patch(
            "custom_components.bionaire_window_fan.controller.LEARNING_TIMEOUT_SECONDS",
            0.01,
        ),
    ):
        await hass.config_entries.async_reload(entry.entry_id)
        with pytest.raises(HomeAssistantError, match="No infrared signal"):
            await _learn(hass, entry, "air_flow")
    hardware.receiver.receive([1, -1])
    assert entry.options["commands"] == before

    # The late signal is not carried into the next transaction either.
    await hass.config_entries.async_reload(entry.entry_id)
    task = _learn(hass, entry, "temperature_up")
    await _armed()
    hardware.receiver.receive()
    await task
    assert entry.options["commands"]["temperatureUp"]["timings"] == SIGNAL
    assert "airFlow" not in entry.options["commands"]


async def test_invalid_capture(
    hass: HomeAssistant, hardware: Hardware, entry: MockConfigEntry
) -> None:
    task = _learn(hass, entry, "air_flow")
    await _armed()
    hardware.receiver.receive([-1, 1])
    with pytest.raises(HomeAssistantError, match="could not be used"):
        await task
    assert "airFlow" not in entry.options["commands"]


async def test_unload_cancels(hass: HomeAssistant, entry: MockConfigEntry) -> None:
    task = _learn(hass, entry, "air_flow")
    await _armed()
    await hass.config_entries.async_unload(entry.entry_id)
    with pytest.raises(HomeAssistantError, match="cancelled"):
        await task


@pytest.mark.parametrize("which", ["receiver"])
async def test_unavailable_receiver_is_not_armed(
    hass: HomeAssistant, hardware: Hardware, entry: MockConfigEntry, which: str
) -> None:
    hardware.set_available(getattr(hardware, which), False)
    with pytest.raises(HomeAssistantError, match="is unavailable"):
        await _learn(hass, entry, "air_flow")
    assert hardware.button.presses == 0

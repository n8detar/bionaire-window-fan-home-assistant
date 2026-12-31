"""Fixtures: a real config entry with fake infrared hardware."""

from dataclasses import dataclass, field
from typing import override

import pytest
from homeassistant.components.button import ButtonEntity
from homeassistant.components.infrared import (
    InfraredEmitterEntity,
    InfraredReceivedSignal,
    InfraredReceiverEntity,
)
from homeassistant.components.infrared.const import DATA_COMPONENT
from homeassistant.core import HomeAssistant
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers.entity_component import EntityComponent
from homeassistant.setup import async_setup_component
from infrared_protocols.commands import Command
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.bionaire_window_fan.const import DOMAIN

SIGNAL = [9000, -4500, 560, -560]


class Emitter(InfraredEmitterEntity):
    """Records what would have been transmitted."""

    _attr_unique_id = "emitter"
    _attr_name = "Emitter"

    def __init__(self) -> None:
        self.sent: list[list[int]] = []

    @override
    async def async_send_command(self, command: Command) -> None:
        self.sent.append(command.get_raw_timings())


class Receiver(InfraredReceiverEntity):
    """Receiver driven by the test."""

    _attr_unique_id = "receiver"
    _attr_name = "Receiver"

    def receive(self, timings: list[int] | None = None) -> None:
        self._handle_received_signal(
            InfraredReceivedSignal(timings=timings or list(SIGNAL), modulation=None)
        )


class LearnButton(ButtonEntity):
    """The learner's learn-mode button."""

    _attr_unique_id = "learn"
    _attr_name = "Learn"

    def __init__(self) -> None:
        self.presses = 0

    @override
    async def async_press(self) -> None:
        self.presses += 1


@dataclass
class Hardware:
    """The fake infrared device."""

    emitter: Emitter = field(default_factory=Emitter)
    receiver: Receiver = field(default_factory=Receiver)
    button: LearnButton = field(default_factory=LearnButton)

    def set_available(self, entity: Emitter | Receiver, available: bool) -> None:
        entity._attr_available = available
        entity.async_write_ha_state()

    @property
    def data(self) -> dict[str, str]:
        registry = er.async_get(self.emitter.hass)
        return {
            key: registry.async_get(entity.entity_id).id
            for key, entity in (
                ("emitter_entity_id", self.emitter),
                ("receiver_entity_id", self.receiver),
                ("learn_button_entity_id", self.button),
            )
        }

    @property
    def user_input(self) -> dict[str, str]:
        return {
            "emitter_entity_id": self.emitter.entity_id,
            "receiver_entity_id": self.receiver.entity_id,
            "learn_button_entity_id": self.button.entity_id,
        }


@pytest.fixture(autouse=True)
def auto_enable_custom_integrations(enable_custom_integrations: None) -> None:
    """Load integrations from this repository."""


@pytest.fixture
async def hardware(hass: HomeAssistant) -> Hardware:
    assert await async_setup_component(hass, "infrared", {})
    assert await async_setup_component(hass, "button", {})
    hw = Hardware()
    await hass.data[DATA_COMPONENT].async_add_entities([hw.emitter, hw.receiver])
    buttons: EntityComponent[ButtonEntity] = hass.data["entity_components"]["button"]
    await buttons.async_add_entities([hw.button])
    return hw


def stored(*commands: str) -> dict[str, dict[str, object]]:
    return {"commands": {c: {"timings": SIGNAL, "modulation": 38000} for c in commands}}


@pytest.fixture
def options() -> dict[str, object]:
    return stored("powerFan", "mode")


@pytest.fixture
async def entry(
    hass: HomeAssistant, hardware: Hardware, options: dict[str, object]
) -> MockConfigEntry:
    config_entry = MockConfigEntry(
        domain=DOMAIN,
        title="Bionaire BWF0910AR",
        data=hardware.data,
        options=options,
        unique_id=hardware.data["emitter_entity_id"],
    )
    config_entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(config_entry.entry_id)
    await hass.async_block_till_done()
    return config_entry


def entity_id(
    hass: HomeAssistant, entry: MockConfigEntry, platform: str, suffix: str
) -> str:
    found = er.async_get(hass).async_get_entity_id(
        platform, DOMAIN, f"{entry.entry_id}_{suffix}"
    )
    assert found
    return found

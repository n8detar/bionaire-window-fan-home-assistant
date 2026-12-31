"""Stored command validation."""

import pytest

from custom_components.bionaire_window_fan.model import (
    LearnedCommand,
    RawLearnedCommand,
)


def test_round_trip() -> None:
    learned = LearnedCommand.from_signal([10, -20], 40000)
    assert LearnedCommand.from_storage(learned.to_storage()) == learned
    command = RawLearnedCommand(learned)
    command.get_raw_timings().append(1)
    assert command.get_raw_timings() == [10, -20]
    assert command.modulation == 40000


@pytest.mark.parametrize(
    ("timings", "modulation"),
    [(None, 1), ([], 1), ([0], 1), ([-1], 1), ([True], 1), ([1], 0), ([1], "x")],
)
def test_invalid(timings: object, modulation: object) -> None:
    with pytest.raises(ValueError, match="must"):
        LearnedCommand.from_signal(timings, modulation)


def test_storage_must_be_object() -> None:
    with pytest.raises(ValueError, match="object"):
        LearnedCommand.from_storage([])

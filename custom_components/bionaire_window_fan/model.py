"""Privacy-safe model for learned raw infrared commands."""

from dataclasses import dataclass
from typing import Self, override

from infrared_protocols.commands import Command as InfraredCommand

from .const import DEFAULT_MODULATION


@dataclass(frozen=True, slots=True)
class LearnedCommand:
    """An exact receiver capture suitable for config-entry option storage."""

    timings: tuple[int, ...]
    modulation: int

    @classmethod
    def from_signal(cls, timings: object, modulation: object) -> Self:
        """Validate and copy a native infrared receiver signal."""
        if not isinstance(timings, list) or not timings:
            msg = "timings must be a non-empty list"
            raise ValueError(msg)
        checked: list[int] = []
        for index, value in enumerate(timings):
            if type(value) is not int or value == 0 or (index % 2 == 0) != (value > 0):
                msg = "timings must alternate positive marks and negative spaces"
                raise ValueError(msg)
            checked.append(value)
        if modulation is None:
            modulation = DEFAULT_MODULATION
        if type(modulation) is not int or modulation <= 0:
            msg = "modulation must be a positive integer or null"
            raise ValueError(msg)
        return cls(tuple(checked), modulation)

    @classmethod
    def from_storage(cls, value: object) -> Self:
        """Parse a command from config-entry options."""
        if not isinstance(value, dict):
            msg = "stored command must be an object"
            raise ValueError(msg)  # noqa: TRY004 - one error type for bad data
        return cls.from_signal(value.get("timings"), value.get("modulation"))

    def to_storage(self) -> dict[str, int | list[int]]:
        """Return JSON-compatible exact capture data."""
        return {"timings": list(self.timings), "modulation": self.modulation}


class RawLearnedCommand(InfraredCommand):
    """Native infrared command backed by exact learned timings."""

    def __init__(self, learned: LearnedCommand) -> None:
        """Initialize a replay command."""
        super().__init__(modulation=learned.modulation)
        self._timings = learned.timings

    @override
    def get_raw_timings(self) -> list[int]:
        """Return an isolated timings list for the emitter."""
        return list(self._timings)

"""One-at-a-time learning transactions."""

import asyncio
from collections.abc import Awaitable, Callable

from .const import BionaireCommand
from .model import LearnedCommand

type SignalHandler = Callable[[list[int], int | None], None]


class LearningError(Exception):
    """Base class for learning failures."""


class LearningInProgressError(LearningError):
    """A second learning transaction was requested."""


class LearningTimeoutError(LearningError):
    """No native receiver signal arrived before the timeout."""


class InvalidCaptureError(LearningError):
    """The received signal cannot be replayed."""


class LearningCancelledError(LearningError):
    """The config entry was unloaded while learning."""


class IrRuntime:
    """Coordinate native IR learning transactions."""

    def __init__(
        self,
        *,
        press_learn: Callable[[], Awaitable[None]],
        subscribe: Callable[[SignalHandler], Callable[[], None]],
        persist: Callable[[BionaireCommand, LearnedCommand], None],
        timeout: float,
    ) -> None:
        """Initialize runtime dependencies."""
        self._press_learn = press_learn
        self._subscribe = subscribe
        self._persist = persist
        self._timeout = timeout
        self._pending: asyncio.Future[LearnedCommand] | None = None

    async def async_learn(self, command: BionaireCommand) -> None:
        """Arm the learner and store the next signal received afterwards.

        The receiver is only subscribed after the learner is armed and is
        released when this call ends, so a signal that arrives before, or after
        a timeout, is never stored.
        """
        if self._pending is not None:
            raise LearningInProgressError
        result: asyncio.Future[LearnedCommand] = (
            asyncio.get_running_loop().create_future()
        )
        self._pending = result
        try:
            await self._press_learn()
            unsubscribe = self._subscribe(self._receive)
            try:
                async with asyncio.timeout(self._timeout):
                    learned = await result
            except TimeoutError as err:
                raise LearningTimeoutError from err
            finally:
                unsubscribe()
            self._persist(command, learned)
        finally:
            self._pending = None

    def cancel(self) -> None:
        """Abort a pending transaction."""
        if self._pending is not None and not self._pending.done():
            self._pending.set_exception(LearningCancelledError())

    def _receive(self, timings: list[int], modulation: int | None) -> None:
        """Resolve the pending transaction with the first signal."""
        if self._pending is None or self._pending.done():
            return
        try:
            self._pending.set_result(LearnedCommand.from_signal(timings, modulation))
        except ValueError:
            self._pending.set_exception(InvalidCaptureError())

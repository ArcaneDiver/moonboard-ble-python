"""Limits on how fast frames are sent (section 7 of the specification)."""

from __future__ import annotations

import math
from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class Pacing:
    """How fast a controller can be fed.

    A controller that receives too much drops the connection, and can stay
    unreachable until its power is removed. The defaults are what an official
    controller was measured to sustain. Raise them only for a controller that you
    know can take more.

    Attributes:
        chunks_per_second: Sustained rate. A frame of up to 12 holds or so takes
            1 to 3 chunks.
        burst_chunks: Largest frame that can be streamed at that rate.
        oversize_interval: Minimum time in seconds after a frame larger than
            `burst_chunks`.
    """

    chunks_per_second: float = 18
    burst_chunks: int = 3
    oversize_interval: float = 1.0

    def __post_init__(self) -> None:
        if self.chunks_per_second <= 0:
            raise ValueError("chunks_per_second must be positive")
        if self.burst_chunks < 1:
            raise ValueError("burst_chunks must be at least 1")
        if self.oversize_interval < 0:
            raise ValueError("oversize_interval must not be negative")

    def interval(self, chunks: int) -> float:
        """Return the time in seconds to leave after starting a frame."""
        interval = chunks / self.chunks_per_second
        if chunks > self.burst_chunks:
            interval = max(interval, self.oversize_interval)
        return interval


class Pacer:
    """Applies a `Pacing` to a sequence of frames."""

    def __init__(self, pacing: Pacing) -> None:
        self._pacing = pacing
        self._ready = -math.inf

    def delay(self, now: float) -> float:
        """Return how long to wait before the next frame can start."""
        return max(0.0, self._ready - now)

    def started(self, chunks: int, now: float) -> None:
        """Record that a frame has just started."""
        self._ready = now + self._pacing.interval(chunks)

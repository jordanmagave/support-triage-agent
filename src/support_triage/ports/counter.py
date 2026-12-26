"""Daily sequence for ticket protocols (``NNNN`` resets every day).

In-memory in tests, Redis ``INCR`` + ``EXPIRE`` in production.
"""

from __future__ import annotations

from datetime import date
from typing import Protocol, runtime_checkable


@runtime_checkable
class DailyCounter(Protocol):
    async def next(self, day: date) -> int:
        """Increment and return the next number for ``day`` (1-based)."""
        ...

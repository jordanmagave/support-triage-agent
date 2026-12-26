from __future__ import annotations

from datetime import date


class InMemoryCounter:
    """Per-day counter with the same semantics as the Redis adapter."""

    def __init__(self) -> None:
        self._by_day: dict[date, int] = {}
        self.calls: list[date] = []

    async def next(self, day: date) -> int:
        self.calls.append(day)
        self._by_day[day] = self._by_day.get(day, 0) + 1
        return self._by_day[day]

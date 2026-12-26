from __future__ import annotations

from dataclasses import dataclass, field

from support_triage.domain.pipeline import Stage
from support_triage.domain.ticket import NewTicket


@dataclass
class StoredTicket:
    ticket: NewTicket
    stage: Stage = Stage.REGISTERED
    comments: list[str] = field(default_factory=list)


class InMemoryCRM:
    """Records tickets, stage moves and comments for assertions."""

    def __init__(self) -> None:
        self.tickets: dict[str, StoredTicket] = {}
        self._sequence = 0

    async def create_ticket(self, ticket: NewTicket) -> str:
        self._sequence += 1
        ticket_id = f"ticket-{self._sequence}"
        self.tickets[ticket_id] = StoredTicket(ticket=ticket)
        return ticket_id

    async def move_to_stage(self, ticket_id: str, stage: Stage) -> None:
        self.tickets[ticket_id].stage = stage

    async def comment(self, ticket_id: str, text: str) -> None:
        self.tickets[ticket_id].comments.append(text)

    async def list_comments(self, ticket_id: str) -> list[str]:
        stored = self.tickets.get(ticket_id)
        return list(stored.comments) if stored else []

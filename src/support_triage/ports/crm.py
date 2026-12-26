"""CRM contract: the subset of the ticket pipeline the agent touches.

The production adapter targets a Bitrix24 smart process; anything with tickets
and a comment timeline fits.
"""

from __future__ import annotations

from typing import Protocol, runtime_checkable

from support_triage.domain.pipeline import Stage
from support_triage.domain.ticket import NewTicket


@runtime_checkable
class CRM(Protocol):
    async def create_ticket(self, ticket: NewTicket) -> str:
        """Open the ticket in the Registered stage and return the CRM's ID."""
        ...

    async def move_to_stage(self, ticket_id: str, stage: Stage) -> None: ...

    async def comment(self, ticket_id: str, text: str) -> None: ...

    async def list_comments(self, ticket_id: str) -> list[str]: ...

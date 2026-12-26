"""``sync_crm`` node: reflect the agent's state into the CRM pipeline.

Builds a :class:`NewTicket` from the state, opens it, attaches the action plan
as a comment and writes the AI snapshot used later for the *proposal changed*
signal. Moving the ticket between stages belongs to the stage handlers, not to
this node.

Defensive by design:

* without the minimum fields (type, subject, category, level, SLA) it does not
  call the CRM at all and returns an empty update;
* a counter failure falls back to sequence ``0``: the ticket matters more than
  a pretty protocol;
* a CRM failure on create is logged and contained;
* a failure on the plan comment or the snapshot keeps the ticket ID, because
  the ticket already exists and downstream nodes need it.
"""

from __future__ import annotations

import logging
from collections.abc import Awaitable, Callable
from datetime import UTC, datetime

from support_triage.agents.state import AgentState
from support_triage.domain.catalog import Category, Level
from support_triage.domain.snapshot import AIProposal, format_marker
from support_triage.domain.text import markdown_to_plain
from support_triage.domain.ticket import Channel, NewTicket, make_ticket_title
from support_triage.ports.counter import DailyCounter
from support_triage.ports.crm import CRM

logger = logging.getLogger(__name__)

_REQUIRED = ("request_type_id", "subject", "category", "level", "sla_hours")

SyncCrmNode = Callable[[AgentState], Awaitable[dict[str, object]]]


def _utc_now() -> datetime:
    return datetime.now(UTC)


def _is_complete(state: AgentState) -> bool:
    return all(state.get(field) is not None for field in _REQUIRED)


def _channel(state: AgentState) -> Channel:
    raw = state.get("channel")
    return Channel(raw) if raw else Channel.WHATSAPP  # the most common origin


def _build_ticket(state: AgentState, *, created_at: datetime, sequence: int) -> NewTicket:
    subject = str(state.get("subject"))
    # The HTTP route may have pre-computed the title to answer the customer
    # with a protocol right away; otherwise build one from the fresh sequence.
    title = state.get("ticket_title") or make_ticket_title(created_at.date(), sequence, subject)
    plan = state.get("action_plan")
    return NewTicket(
        channel=_channel(state),
        created_at=created_at,
        title=title,
        subject=subject,
        description=state.get("message") or "",
        request_type_id=int(state.get("request_type_id") or 0),
        category=Category(str(state.get("category"))),
        level=Level(str(state.get("level"))),
        sla_hours=int(state.get("sla_hours") or 0),
        contact_name=state.get("contact_name"),
        contact_phone=state.get("contact_phone") or state.get("sender"),
        contact_email=state.get("contact_email"),
        action_plan=markdown_to_plain(plan) if plan else None,
    )


def create_sync_crm_node(
    crm: CRM, counter: DailyCounter, *, now: Callable[[], datetime] = _utc_now
) -> SyncCrmNode:
    async def sync_crm(state: AgentState) -> dict[str, object]:
        if not _is_complete(state):
            logger.warning("sync_crm skipped: incomplete state.")
            return {}

        created_at = now()
        try:
            sequence = await counter.next(created_at.date())
        except Exception:
            logger.exception("Daily counter failed; using sequence 0.")
            sequence = 0

        try:
            ticket = _build_ticket(state, created_at=created_at, sequence=sequence)
        except (ValueError, KeyError) as exc:
            logger.warning("sync_crm skipped: could not build the ticket: %r", exc)
            return {}

        try:
            ticket_id = await crm.create_ticket(ticket)
        except Exception:
            logger.exception("CRM failed to create the ticket.")
            return {}

        if ticket.action_plan:
            try:
                await crm.comment(ticket_id, ticket.action_plan)
            except Exception:
                logger.exception("Failed to comment the action plan on %s.", ticket_id)

        try:
            proposal = AIProposal(
                request_type_id=ticket.request_type_id,
                subject=ticket.subject,
                category=ticket.category,
                level=ticket.level,
                sla_hours=ticket.sla_hours,
                plan_summary=ticket.action_plan,
            )
            await crm.comment(ticket_id, format_marker(proposal))
        except Exception:
            logger.exception("Failed to write the AI snapshot on %s.", ticket_id)

        logger.info("Ticket opened: id=%s title=%s", ticket_id, ticket.title)
        return {"ticket_id": ticket_id, "ticket_title": ticket.title}

    return sync_crm

"""State shared by every node of the triage graph.

Each node receives the current state and returns a partial update; LangGraph
merges it. ``total=False`` because fields are filled progressively: right after
intake only the message, the sender and the channel exist.
"""

from __future__ import annotations

from typing_extensions import TypedDict


class AgentState(TypedDict, total=False):
    # --- Intake (normalised from any channel) ------------------------------
    message: str
    """The customer's request, verbatim."""
    sender: str
    """Phone, e-mail or ID of the sender, depending on the channel."""
    channel: str | None

    # --- Contact details (from the web form, when present) -----------------
    contact_name: str | None
    contact_phone: str | None
    contact_email: str | None

    # --- Classification (classifier node) ----------------------------------
    request_type_id: int | None
    subject: str | None
    """Short, case-specific subject written by the model, for the ticket title."""
    intent_summary: str | None
    """The customer's intent in at most ten words; the retrieval query."""

    # --- Governance metadata (looked up in the catalog, never generated) ---
    category: str | None
    level: str | None
    sla_hours: int | None
    raci_flow: str | None

    # --- Human in the loop --------------------------------------------------
    handoff_to_human: bool

    # --- Action plan (action_plan node, via RAG) ---------------------------
    action_plan: str | None
    """Always a suggestion. The consultant decides whether to follow it."""

    # --- CRM (sync_crm node) -------------------------------------------------
    ticket_id: str | None
    ticket_title: str | None

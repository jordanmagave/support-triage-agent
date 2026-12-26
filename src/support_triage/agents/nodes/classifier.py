"""``classifier`` node: map a free-text request to exactly one catalog entry.

The model is forced into structured output (request type ID, subject, intent
summary). The ID is then looked up in the governance catalog, which supplies
category, level, SLA and RACI. The model never invents those.

Any failure (provider error, empty message, an ID outside the catalog) falls
back to general triage with a human handoff. The node never raises into the
graph: a support request must always become a ticket.
"""

from __future__ import annotations

import logging
from collections.abc import Awaitable, Callable

from pydantic import BaseModel, Field, field_validator

from support_triage.agents.state import AgentState
from support_triage.domain.catalog import CATALOG, GENERAL_TRIAGE_ID, RequestType
from support_triage.ports.llm import LLM

logger = logging.getLogger(__name__)

_MAX_SUMMARY_WORDS = 10

ClassifierNode = Callable[[AgentState], Awaitable[dict[str, object]]]


class Classification(BaseModel):
    """Structured output the model must produce."""

    request_type_id: int = Field(..., description="Integer ID chosen STRICTLY from the catalog provided.")
    subject: str = Field(
        ...,
        description=(
            "Short, specific summary of what actually happened (up to 8 words). "
            "NEVER a copy of the request type's name."
        ),
    )
    intent_summary: str = Field(..., description="The customer's intent in at most 10 words.")

    @field_validator("intent_summary")
    @classmethod
    def _at_most_ten_words(cls, value: str) -> str:
        return " ".join(value.split()[:_MAX_SUMMARY_WORDS])


def _render_catalog() -> str:
    return "\n".join(
        f"- ID {t.id}: {t.name} ({t.category.value} | {t.level.value})"
        for t in sorted(CATALOG.values(), key=lambda t: t.id)
    )


def build_system_prompt() -> str:
    return (
        "You are the classification agent of a school's support desk. Map the request "
        "of a parent or student to EXACTLY ONE ID from the catalog below. Never "
        "invent an ID outside the list.\n\n"
        f"Valid request types:\n{_render_catalog()}\n\n"
        f"If the message is ambiguous or matches nothing, use ID {GENERAL_TRIAGE_ID} "
        "(general triage).\n\n"
        "The 'subject' must be a short, specific summary of the case the customer "
        "reports, what actually happened, and NEVER a copy of the request type's "
        "name. Example: for 'Billing or invoice error', a valid subject is "
        "'March invoice charged twice'. Also write the intent in at most 10 words."
    )


def _update_from(
    request_type: RequestType, *, subject: str, intent_summary: str, force_handoff: bool
) -> dict[str, object]:
    return {
        "request_type_id": request_type.id,
        "subject": subject,
        "intent_summary": intent_summary,
        "category": request_type.category.value,
        "level": request_type.level.value,
        "sla_hours": request_type.sla_hours,
        "raci_flow": request_type.raci.flow(),
        "handoff_to_human": force_handoff or request_type.forces_handoff,
    }


def _fallback(reason: str) -> dict[str, object]:
    logger.warning("Classification fell back to general triage: %s", reason)
    return _update_from(
        CATALOG[GENERAL_TRIAGE_ID],
        subject="General triage",
        intent_summary="General triage: automatic classification unavailable",
        force_handoff=True,
    )


def create_classifier_node(llm: LLM) -> ClassifierNode:
    async def classifier(state: AgentState) -> dict[str, object]:
        message = (state.get("message") or "").strip()
        if not message:
            return _fallback("empty message")

        try:
            result = await llm.structured(system=build_system_prompt(), user=message, schema=Classification)
        except Exception as exc:
            logger.exception("Classifier LLM call failed.")
            return _fallback(f"LLM error: {exc!r}")

        request_type = CATALOG.get(result.request_type_id)
        if request_type is None:
            return _fallback(f"ID {result.request_type_id} is not in the catalog")

        logger.info(
            "Classified: id=%s category=%s level=%s sla=%sh",
            request_type.id,
            request_type.category.value,
            request_type.level.value,
            request_type.sla_hours,
        )
        return _update_from(
            request_type,
            subject=result.subject,
            intent_summary=result.intent_summary,
            force_handoff=False,
        )

    return classifier

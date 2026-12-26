"""``action_plan`` node: a suggested plan grounded in documents and precedent.

Retrieves from two corpora, institutional documents and past deliberations,
using the classifier's intent summary as the query, then asks the model for a
numbered, plain-text plan. On any failure the plan is ``None`` and the case is
handed to a person; the node never raises into the graph.

The node does not touch ``handoff_to_human`` on success: a critical case still
gets a plan, because the person taking it over needs the suggestion too.
"""

from __future__ import annotations

import logging
from collections.abc import Awaitable, Callable

from support_triage.agents.state import AgentState
from support_triage.ports.llm import LLM
from support_triage.ports.vector_store import SearchResult, VectorStore

logger = logging.getLogger(__name__)

DOCUMENTS_COLLECTION = "institutional_documents"
DELIBERATIONS_COLLECTION = "deliberation_history"
_K_DOCUMENTS = 5
_K_DELIBERATIONS = 3
_SNIPPET_CHARS = 300

ActionPlanNode = Callable[[AgentState], Awaitable[dict[str, object]]]


def build_system_prompt(state: AgentState) -> str:
    category = state.get("category") or "not informed"
    level = state.get("level") or "not informed"
    sla = state.get("sla_hours")
    return (
        "You are the support assistant of a school. Suggest an objective action plan, "
        "grounded in the institutional documents below, to help the human consultant "
        "resolve the request.\n\n"
        f"Category: {category}\n"
        f"Escalation level: {level}\n"
        f"SLA: {f'{sla}h' if sla else 'not informed'}\n\n"
        "IMPORTANT: you are SUGGESTING; the human consultant decides. Be direct, use "
        "institutional language, number the steps. If the documents do not cover the "
        "case, say so clearly.\n\n"
        "RESPONSE FORMAT: plain text, no markdown. No # headers, **bold**, *italics*, "
        "`code` or bullets with - or *. Separate sections with blank lines and number "
        "steps as '1.', '2.', '3.'."
    )


def _render(results: list[SearchResult], title: str) -> str:
    if not results:
        return f"[{title}: nothing found]"
    lines = "\n".join(f"- (score={r.score:.2f}) {r.document.text[:_SNIPPET_CHARS]}" for r in results)
    return f"### {title}\n{lines}"


def build_user_prompt(summary: str, documents: list[SearchResult], deliberations: list[SearchResult]) -> str:
    return (
        f"Request: {summary}\n\n"
        f"{_render(documents, 'Institutional documents')}\n\n"
        f"{_render(deliberations, 'Past deliberations')}\n\n"
        "Based on the context above, suggest the action plan for this request."
    )


def _fallback(reason: str) -> dict[str, object]:
    logger.warning("Action plan fell back: %s", reason)
    return {"action_plan": None, "handoff_to_human": True}


def create_action_plan_node(
    llm: LLM,
    vector_store: VectorStore,
    *,
    documents_collection: str = DOCUMENTS_COLLECTION,
    deliberations_collection: str = DELIBERATIONS_COLLECTION,
) -> ActionPlanNode:
    async def action_plan(state: AgentState) -> dict[str, object]:
        summary = (state.get("intent_summary") or "").strip()
        if not summary:
            return _fallback("empty intent summary")

        try:
            documents = await vector_store.search(documents_collection, summary, k=_K_DOCUMENTS)
            deliberations = await vector_store.search(deliberations_collection, summary, k=_K_DELIBERATIONS)
        except Exception as exc:
            logger.exception("Vector search failed.")
            return _fallback(f"vector search error: {exc!r}")

        try:
            plan = await llm.complete(
                system=build_system_prompt(state),
                user=build_user_prompt(summary, documents, deliberations),
            )
        except Exception as exc:
            logger.exception("Action plan LLM call failed.")
            return _fallback(f"LLM error: {exc!r}")

        logger.info("Action plan ready: documents=%d deliberations=%d", len(documents), len(deliberations))
        return {"action_plan": plan}

    return action_plan

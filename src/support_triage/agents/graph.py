"""Graph composition.

Two shapes share the same nodes:

* :func:`build_triage_graph`: ``classifier -> action_plan -> sync_crm``, the
  whole flow for asynchronous intake (a queue consumer, a batch import).
* :func:`build_post_classifier_graph`: ``action_plan -> sync_crm``. In
  production the HTTP route runs the classifier inline, so it can answer the
  customer with a protocol in under a second, and hands the slow part (RAG plus
  CRM) to this graph in the background.

There is no conditional routing on purpose: a critical case still gets a plan
and a ticket. ``handoff_to_human`` changes who picks it up, not whether it exists.
"""

from __future__ import annotations

from typing import Any

from langgraph.graph import END, START, StateGraph

from support_triage.agents.nodes.action_plan import (
    DELIBERATIONS_COLLECTION,
    DOCUMENTS_COLLECTION,
    create_action_plan_node,
)
from support_triage.agents.nodes.classifier import create_classifier_node
from support_triage.agents.nodes.sync_crm import create_sync_crm_node
from support_triage.agents.state import AgentState
from support_triage.ports.counter import DailyCounter
from support_triage.ports.crm import CRM
from support_triage.ports.llm import LLM
from support_triage.ports.vector_store import VectorStore


def _build(
    llm: LLM,
    vector_store: VectorStore,
    crm: CRM,
    counter: DailyCounter,
    *,
    with_classifier: bool,
    documents_collection: str,
    deliberations_collection: str,
) -> Any:
    # LangGraph types node callables by their return as a state partial; ours
    # return dict[str, object] updates, which it accepts at runtime.
    graph = StateGraph(AgentState)
    if with_classifier:
        graph.add_node("classifier", create_classifier_node(llm))  # type: ignore[call-overload]
    graph.add_node(  # type: ignore[call-overload]
        "action_plan",
        create_action_plan_node(
            llm,
            vector_store,
            documents_collection=documents_collection,
            deliberations_collection=deliberations_collection,
        ),
    )
    graph.add_node("sync_crm", create_sync_crm_node(crm, counter))  # type: ignore[call-overload]
    if with_classifier:
        graph.add_edge(START, "classifier")
        graph.add_edge("classifier", "action_plan")
    else:
        graph.add_edge(START, "action_plan")
    graph.add_edge("action_plan", "sync_crm")
    graph.add_edge("sync_crm", END)
    return graph.compile()


def build_triage_graph(
    llm: LLM,
    vector_store: VectorStore,
    crm: CRM,
    counter: DailyCounter,
    *,
    documents_collection: str = DOCUMENTS_COLLECTION,
    deliberations_collection: str = DELIBERATIONS_COLLECTION,
) -> Any:
    return _build(
        llm,
        vector_store,
        crm,
        counter,
        with_classifier=True,
        documents_collection=documents_collection,
        deliberations_collection=deliberations_collection,
    )


def build_post_classifier_graph(
    llm: LLM,
    vector_store: VectorStore,
    crm: CRM,
    counter: DailyCounter,
    *,
    documents_collection: str = DOCUMENTS_COLLECTION,
    deliberations_collection: str = DELIBERATIONS_COLLECTION,
) -> Any:
    return _build(
        llm,
        vector_store,
        crm,
        counter,
        with_classifier=False,
        documents_collection=documents_collection,
        deliberations_collection=deliberations_collection,
    )

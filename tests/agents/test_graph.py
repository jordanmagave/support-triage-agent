from support_triage.agents.graph import build_post_classifier_graph, build_triage_graph
from support_triage.agents.nodes.classifier import Classification
from support_triage.agents.state import AgentState
from support_triage.fakes import InMemoryCounter, InMemoryCRM, KeywordVectorStore, ScriptedLLM
from support_triage.ports.vector_store import VectorDocument

DOCS = "docs_test"
PAST = "past_test"
PLAN = "1. Check the contract. 2. Ask finance. 3. Reply."


def classification(request_type_id: int = 7) -> Classification:
    return Classification(
        request_type_id=request_type_id,
        subject="Invoice charged twice",
        intent_summary="duplicate charge on the invoice",
    )


async def test_the_full_graph_classifies_plans_and_opens_a_ticket(base_state: AgentState) -> None:
    store = KeywordVectorStore()
    await store.index(
        DOCS, [VectorDocument(id="d1", text="duplicate charge on the invoice: finance acts in 24h")]
    )
    crm = InMemoryCRM()
    llm = ScriptedLLM(structured_reply=classification(), text_reply=PLAN)
    graph = build_triage_graph(
        llm, store, crm, InMemoryCounter(), documents_collection=DOCS, deliberations_collection=PAST
    )

    final = await graph.ainvoke(base_state)

    assert final["request_type_id"] == 7
    assert final["action_plan"] == PLAN
    assert final["ticket_id"] == "ticket-1"
    assert final["ticket_title"].startswith("TKT-")
    [stored] = crm.tickets.values()
    assert stored.comments[0] == PLAN
    assert stored.comments[1].startswith("[ai-snapshot]")
    # classifier, then action_plan: two model calls, in that order
    assert len(llm.calls) == 2


async def test_a_provider_outage_still_ends_in_a_ticket_for_a_person(base_state: AgentState) -> None:
    """Classifier and planner both fail: general triage, handoff, and the ticket exists anyway."""
    crm = InMemoryCRM()
    graph = build_triage_graph(
        ScriptedLLM(error=RuntimeError("provider down")), KeywordVectorStore(), crm, InMemoryCounter()
    )

    final = await graph.ainvoke(base_state)

    assert final["request_type_id"] == 0
    assert final["handoff_to_human"] is True
    assert final["action_plan"] is None
    assert len(crm.tickets) == 1


async def test_post_classifier_graph_skips_the_classifier(classified_state: AgentState) -> None:
    llm = ScriptedLLM(text_reply=PLAN)
    crm = InMemoryCRM()
    graph = build_post_classifier_graph(llm, KeywordVectorStore(), crm, InMemoryCounter())

    final = await graph.ainvoke(classified_state)

    assert final["ticket_id"] == "ticket-1"
    assert len(llm.calls) == 1  # only the planner


async def test_intake_fields_survive_the_graph(classified_state: AgentState) -> None:
    graph = build_post_classifier_graph(
        ScriptedLLM(text_reply=PLAN), KeywordVectorStore(), InMemoryCRM(), InMemoryCounter()
    )

    final = await graph.ainvoke(classified_state)

    assert final["message"] == classified_state["message"]
    assert final["sender"] == classified_state["sender"]
    assert final["channel"] == "whatsapp"


async def test_invocations_do_not_share_state(classified_state: AgentState) -> None:
    crm = InMemoryCRM()
    graph = build_post_classifier_graph(
        ScriptedLLM(text_reply=PLAN), KeywordVectorStore(), crm, InMemoryCounter()
    )

    await graph.ainvoke(AgentState(**classified_state))  # type: ignore[typeddict-item]
    await graph.ainvoke(AgentState(**classified_state))  # type: ignore[typeddict-item]

    assert len(crm.tickets) == 2

from support_triage.agents.nodes.action_plan import create_action_plan_node
from support_triage.agents.state import AgentState
from support_triage.fakes import KeywordVectorStore, ScriptedLLM
from support_triage.ports.vector_store import SearchResult, VectorDocument

DOCS = "docs"
PAST = "past"
PLAN = "1. Check the contract. 2. Ask finance. 3. Reply within 48h."


def node(llm: ScriptedLLM, store: object | None = None):  # type: ignore[no-untyped-def]
    return create_action_plan_node(
        llm,
        store or KeywordVectorStore(),  # type: ignore[arg-type]
        documents_collection=DOCS,
        deliberations_collection=PAST,
    )


async def test_the_plan_is_grounded_in_both_corpora(classified_state: AgentState) -> None:
    store = KeywordVectorStore()
    await store.index(
        DOCS, [VectorDocument(id="d1", text="Duplicate charge policy: finance acts within 24h.")]
    )
    await store.index(
        PAST, [VectorDocument(id="p1", text="Duplicate invoice solved by finance reissuing it.")]
    )
    llm = ScriptedLLM(text_reply=PLAN)

    update = await node(llm, store)(classified_state)

    assert update["action_plan"] == PLAN
    assert update.get("handoff_to_human") is not True
    system, user = llm.calls[0]
    assert "Financial" in system
    assert "Duplicate tuition charge" in user
    assert "Duplicate charge policy" in user
    assert "Duplicate invoice solved" in user


async def test_an_empty_corpus_still_produces_a_plan(classified_state: AgentState) -> None:
    llm = ScriptedLLM(text_reply=PLAN)

    update = await node(llm)(classified_state)

    assert update["action_plan"] == PLAN
    assert "nothing found" in llm.calls[0][1]


async def test_without_an_intent_summary_it_hands_off_without_calling_the_model(
    base_state: AgentState,
) -> None:
    base_state["intent_summary"] = "   "
    llm = ScriptedLLM(error=AssertionError("the LLM must not be called"))

    update = await node(llm)(base_state)

    assert update == {"action_plan": None, "handoff_to_human": True}
    assert llm.calls == []


async def test_a_vector_store_error_hands_off(classified_state: AgentState) -> None:
    class BrokenStore:
        async def index(self, collection: str, documents: list[VectorDocument]) -> None:
            pass

        async def search(self, collection: str, query: str, *, k: int = 5) -> list[SearchResult]:
            raise RuntimeError("vector index unavailable")

    llm = ScriptedLLM(error=AssertionError("the LLM must not be called"))

    update = await node(llm, BrokenStore())(classified_state)

    assert update == {"action_plan": None, "handoff_to_human": True}


async def test_a_provider_error_hands_off(classified_state: AgentState) -> None:
    update = await node(ScriptedLLM(error=RuntimeError("LLM timeout")))(classified_state)

    assert update == {"action_plan": None, "handoff_to_human": True}


async def test_a_critical_case_still_gets_a_plan_and_keeps_its_handoff(
    classified_state: AgentState,
) -> None:
    """The person taking over needs the suggestion too; the node leaves the flag alone."""
    classified_state.update(request_type_id=14, handoff_to_human=True)

    update = await node(ScriptedLLM(text_reply=PLAN))(classified_state)

    assert update["action_plan"] == PLAN
    assert "handoff_to_human" not in update


async def test_the_fallback_never_touches_the_classification(base_state: AgentState) -> None:
    base_state.update(intent_summary=None, request_type_id=7)

    update = await node(ScriptedLLM())(base_state)

    assert "request_type_id" not in update

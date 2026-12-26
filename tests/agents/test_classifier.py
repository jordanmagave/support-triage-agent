from support_triage.agents.nodes.classifier import (
    Classification,
    build_system_prompt,
    create_classifier_node,
)
from support_triage.agents.state import AgentState
from support_triage.domain.catalog import CATALOG, GENERAL_TRIAGE_ID
from support_triage.fakes import ScriptedLLM


def test_prompt_lists_every_catalog_id() -> None:
    prompt = build_system_prompt()

    assert all(f"ID {request_type_id}:" in prompt for request_type_id in CATALOG)


def test_prompt_asks_for_a_subject_distinct_from_the_type_name() -> None:
    prompt = build_system_prompt().lower()

    assert "subject" in prompt
    assert "never a copy of the request type's name" in prompt


def test_intent_summary_is_capped_at_ten_words() -> None:
    result = Classification(request_type_id=7, subject="x", intent_summary=" ".join(["w"] * 15))

    assert len(result.intent_summary.split()) == 10


async def test_classifies_and_enriches_the_state_from_the_catalog(base_state: AgentState) -> None:
    llm = ScriptedLLM(
        structured_reply=Classification(
            request_type_id=7,
            subject="Invoice charged twice",
            intent_summary="Duplicate tuition charge on this month's invoice",
        )
    )

    update = await create_classifier_node(llm)(base_state)

    assert update["request_type_id"] == 7
    assert update["category"] == "Financial"
    assert update["level"] == "N2"
    assert update["sla_hours"] == 48
    assert update["raci_flow"] == "C/R/A/I"
    assert update["handoff_to_human"] is False
    assert update["subject"] == "Invoice charged twice"


async def test_the_customer_message_goes_to_the_model_verbatim(base_state: AgentState) -> None:
    llm = ScriptedLLM(structured_reply=Classification(request_type_id=7, subject="s", intent_summary="i"))

    await create_classifier_node(llm)(base_state)

    assert llm.calls[0][1] == base_state["message"]


async def test_a_safeguarding_case_forces_a_handoff(base_state: AgentState) -> None:
    llm = ScriptedLLM(
        structured_reply=Classification(
            request_type_id=14, subject="Serious report", intent_summary="Report of harassment at school"
        )
    )

    update = await create_classifier_node(llm)(base_state)

    assert update["request_type_id"] == 14
    assert update["handoff_to_human"] is True


async def test_an_id_outside_the_catalog_falls_back_to_triage(base_state: AgentState) -> None:
    llm = ScriptedLLM(structured_reply=Classification(request_type_id=999, subject="x", intent_summary="x"))

    update = await create_classifier_node(llm)(base_state)

    assert update["request_type_id"] == GENERAL_TRIAGE_ID
    assert update["handoff_to_human"] is True


async def test_a_provider_error_falls_back_to_triage(base_state: AgentState) -> None:
    update = await create_classifier_node(ScriptedLLM(error=RuntimeError("timeout")))(base_state)

    assert update["request_type_id"] == GENERAL_TRIAGE_ID
    assert update["handoff_to_human"] is True


async def test_an_empty_message_never_reaches_the_model(base_state: AgentState) -> None:
    base_state["message"] = "   "
    llm = ScriptedLLM(error=AssertionError("the LLM must not be called"))

    update = await create_classifier_node(llm)(base_state)

    assert update["request_type_id"] == GENERAL_TRIAGE_ID
    assert update["handoff_to_human"] is True
    assert llm.calls == []

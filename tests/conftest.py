from __future__ import annotations

import pytest

from support_triage.agents.state import AgentState
from support_triage.fakes import InMemoryCRM


@pytest.fixture
def crm() -> InMemoryCRM:
    return InMemoryCRM()


@pytest.fixture
def base_state() -> AgentState:
    """State right after intake: only the message, the sender and the channel."""
    return AgentState(
        message="There is an error on this month's invoice, the tuition was charged twice.",
        sender="+5511999998888",
        channel="whatsapp",
        handoff_to_human=False,
    )


@pytest.fixture
def classified_state(base_state: AgentState) -> AgentState:
    """State after the classifier: a billing error (Financial, N2, 48h)."""
    base_state.update(
        request_type_id=7,
        subject="Invoice charged twice",
        intent_summary="Duplicate tuition charge on this month's invoice",
        category="Financial",
        level="N2",
        sla_hours=48,
        raci_flow="C/R/A/I",
    )
    return base_state

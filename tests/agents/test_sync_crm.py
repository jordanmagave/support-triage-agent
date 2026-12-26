from datetime import UTC, datetime

from support_triage.agents.nodes.sync_crm import create_sync_crm_node
from support_triage.agents.state import AgentState
from support_triage.domain.pipeline import Stage
from support_triage.domain.snapshot import extract_snapshot
from support_triage.domain.ticket import Channel, NewTicket
from support_triage.fakes import InMemoryCounter, InMemoryCRM

NOW = datetime(2026, 5, 26, 14, 30, tzinfo=UTC)
PLAN = "1. Check the contract. 2. Ask finance."


def node(crm: InMemoryCRM, counter: object | None = None):  # type: ignore[no-untyped-def]
    return create_sync_crm_node(crm, counter or InMemoryCounter(), now=lambda: NOW)  # type: ignore[arg-type]


def planned(state: AgentState, **override: object) -> AgentState:
    state["action_plan"] = PLAN
    state.update(override)  # type: ignore[typeddict-item]
    return state


async def test_opens_the_ticket_and_returns_its_id_and_title(
    classified_state: AgentState, crm: InMemoryCRM
) -> None:
    update = await node(crm)(planned(classified_state))

    assert update == {"ticket_id": "ticket-1", "ticket_title": "TKT-20260526-0001-Invoice-charged-twice"}
    [stored] = crm.tickets.values()
    assert stored.stage is Stage.REGISTERED
    assert stored.ticket.request_type_id == 7
    assert stored.ticket.description == classified_state["message"]
    assert stored.ticket.sla_hours == 48
    assert stored.ticket.channel is Channel.WHATSAPP
    assert stored.ticket.contact_phone == classified_state["sender"]


async def test_the_plan_becomes_a_comment_then_the_snapshot(
    classified_state: AgentState, crm: InMemoryCRM
) -> None:
    await node(crm)(planned(classified_state))

    [stored] = crm.tickets.values()
    assert stored.comments[0] == PLAN
    assert stored.comments[1].startswith("[ai-snapshot]")


async def test_markdown_in_the_plan_is_flattened_for_the_timeline(
    classified_state: AgentState, crm: InMemoryCRM
) -> None:
    await node(crm)(planned(classified_state, action_plan="**Plan**\n1. Ask `finance`."))

    [stored] = crm.tickets.values()
    assert stored.comments[0] == "Plan\n1. Ask finance."


async def test_without_a_plan_only_the_snapshot_is_written(
    classified_state: AgentState, crm: InMemoryCRM
) -> None:
    await node(crm)(planned(classified_state, action_plan=None))

    [stored] = crm.tickets.values()
    assert len(stored.comments) == 1
    assert '"plan_summary":null' in stored.comments[0]


async def test_the_snapshot_carries_the_ai_proposal(classified_state: AgentState, crm: InMemoryCRM) -> None:
    await node(crm)(planned(classified_state))

    [stored] = crm.tickets.values()
    snapshot = extract_snapshot(stored.comments)
    assert snapshot is not None
    assert snapshot.request_type_id == 7
    assert snapshot.subject == "Invoice charged twice"
    assert snapshot.plan_summary == PLAN


async def test_a_critical_case_still_gets_a_ticket(classified_state: AgentState, crm: InMemoryCRM) -> None:
    update = await node(crm)(
        planned(
            classified_state, request_type_id=14, category="Administrative", level="N3", handoff_to_human=True
        )
    )

    assert update["ticket_id"] == "ticket-1"


async def test_a_pre_computed_title_is_kept(classified_state: AgentState, crm: InMemoryCRM) -> None:
    """The HTTP route may answer the customer with a protocol before this node runs."""
    update = await node(crm)(planned(classified_state, ticket_title="TKT-20260526-0042-From-the-route"))

    assert update["ticket_title"] == "TKT-20260526-0042-From-the-route"


async def test_missing_channel_defaults_to_whatsapp(classified_state: AgentState, crm: InMemoryCRM) -> None:
    await node(crm)(planned(classified_state, channel=None))

    [stored] = crm.tickets.values()
    assert stored.ticket.channel is Channel.WHATSAPP


async def test_an_unclassified_state_never_reaches_the_crm(base_state: AgentState, crm: InMemoryCRM) -> None:
    assert await node(crm)(base_state) == {}
    assert crm.tickets == {}


async def test_each_required_field_is_checked(classified_state: AgentState) -> None:
    for field in ("request_type_id", "subject", "category", "level", "sla_hours"):
        crm = InMemoryCRM()
        state = AgentState(**classified_state)  # type: ignore[typeddict-item]
        state[field] = None  # type: ignore[literal-required]

        assert await node(crm)(state) == {}, field
        assert crm.tickets == {}


async def test_a_crm_failure_on_create_is_contained(classified_state: AgentState) -> None:
    class DownCRM(InMemoryCRM):
        async def create_ticket(self, ticket: NewTicket) -> str:
            raise RuntimeError("CRM unavailable")

    assert await node(DownCRM())(planned(classified_state)) == {}


async def test_a_comment_failure_keeps_the_ticket_id(classified_state: AgentState) -> None:
    class NoComments(InMemoryCRM):
        async def comment(self, ticket_id: str, text: str) -> None:
            raise RuntimeError("timeout")

    update = await node(NoComments())(planned(classified_state))

    assert update["ticket_id"] == "ticket-1"


async def test_a_snapshot_failure_keeps_the_ticket_and_the_plan(classified_state: AgentState) -> None:
    class SnapshotFails(InMemoryCRM):
        async def comment(self, ticket_id: str, text: str) -> None:
            if text.startswith("[ai-snapshot]"):
                raise RuntimeError("timeout")
            await super().comment(ticket_id, text)

    crm = SnapshotFails()

    update = await node(crm)(planned(classified_state))

    assert update["ticket_id"] == "ticket-1"
    assert crm.tickets["ticket-1"].comments == [PLAN]


async def test_the_sequence_comes_from_the_daily_counter(base_state: AgentState, crm: InMemoryCRM) -> None:
    counter = InMemoryCounter()
    sync = node(crm, counter)
    fields = {
        "request_type_id": 7,
        "subject": "Invoice charged twice",
        "category": "Financial",
        "level": "N2",
        "sla_hours": 48,
    }

    first = await sync(AgentState(**base_state, **fields))  # type: ignore[typeddict-item]
    second = await sync(AgentState(**base_state, **fields))  # type: ignore[typeddict-item]

    assert first["ticket_title"] == "TKT-20260526-0001-Invoice-charged-twice"
    assert second["ticket_title"] == "TKT-20260526-0002-Invoice-charged-twice"
    assert counter.calls == [NOW.date(), NOW.date()]


async def test_a_broken_counter_falls_back_to_sequence_zero(
    classified_state: AgentState, crm: InMemoryCRM
) -> None:
    class BrokenCounter:
        async def next(self, day: object) -> int:
            raise RuntimeError("redis down")

    update = await node(crm, BrokenCounter())(planned(classified_state))

    assert update["ticket_title"] == "TKT-20260526-0000-Invoice-charged-twice"

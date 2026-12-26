"""Run the whole triage graph once, end to end, with in-memory adapters.

    uv run python -m support_triage.demo

No credentials and no network: the LLM is scripted, the vector index is a
keyword matcher and the CRM is a dictionary. What it shows is the wiring.
"""

from __future__ import annotations

import asyncio
import textwrap

from support_triage.agents.graph import build_triage_graph
from support_triage.agents.nodes.action_plan import (
    DELIBERATIONS_COLLECTION,
    DOCUMENTS_COLLECTION,
)
from support_triage.agents.nodes.classifier import Classification
from support_triage.fakes import InMemoryCounter, InMemoryCRM, KeywordVectorStore, ScriptedLLM
from support_triage.ports.vector_store import VectorDocument

MESSAGE = "Hi, my March invoice came with the tuition charged twice. Can you fix it?"


class _DemoLLM(ScriptedLLM):
    def __init__(self) -> None:
        super().__init__(
            structured_reply=Classification(
                request_type_id=7,
                subject="March invoice charged twice",
                intent_summary="duplicate tuition charge on the march invoice",
            ),
            text_reply=(
                "**Suggested plan**\n"
                "1. Check the March invoice against the contract.\n"
                "2. Ask finance to cancel the duplicate charge within 24h.\n"
                "3. Send the corrected invoice and confirm with the family."
            ),
        )


async def main() -> None:
    store = KeywordVectorStore()
    await store.index(
        DOCUMENTS_COLLECTION,
        [
            VectorDocument(
                id="billing-policy", text="duplicate charge on an invoice: finance cancels it within 24h"
            )
        ],
    )
    await store.index(
        DELIBERATIONS_COLLECTION,
        [VectorDocument(id="case-0412", text="duplicate tuition charge solved by reissuing the invoice")],
    )
    crm = InMemoryCRM()
    graph = build_triage_graph(_DemoLLM(), store, crm, InMemoryCounter())

    final = await graph.ainvoke({"message": MESSAGE, "sender": "+5511900000000", "channel": "whatsapp"})

    stored = crm.tickets[final["ticket_id"]]
    print(f"title:    {stored.ticket.title}")
    ticket = stored.ticket
    print(f"category: {ticket.category.value} | {ticket.level.value} | SLA {ticket.sla_hours}h")
    print(f"handoff:  {final['handoff_to_human']}")
    print("comments:")
    for comment in stored.comments:
        print(textwrap.indent(comment, "  "))


if __name__ == "__main__":
    asyncio.run(main())

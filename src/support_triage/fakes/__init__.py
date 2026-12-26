"""In-memory implementations of every port. Used by the tests and the demo."""

from support_triage.fakes.counter import InMemoryCounter
from support_triage.fakes.crm import InMemoryCRM, StoredTicket
from support_triage.fakes.llm import ScriptedLLM
from support_triage.fakes.vector_store import KeywordVectorStore

__all__ = ["InMemoryCRM", "InMemoryCounter", "KeywordVectorStore", "ScriptedLLM", "StoredTicket"]

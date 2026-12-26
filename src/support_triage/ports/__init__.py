"""Hexagonal ports: Protocols only, no I/O. Real adapters implement these."""

from support_triage.ports.counter import DailyCounter
from support_triage.ports.crm import CRM
from support_triage.ports.llm import LLM
from support_triage.ports.vector_store import SearchResult, VectorDocument, VectorStore

__all__ = ["CRM", "LLM", "DailyCounter", "SearchResult", "VectorDocument", "VectorStore"]

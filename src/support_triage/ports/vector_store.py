"""Vector index contract for retrieval.

Two corpora share it: institutional documents (stable) and the history of past
deliberations (grows with every closed case, which is how the assistant learns
from the team without fine-tuning anything).
"""

from __future__ import annotations

from typing import Protocol, runtime_checkable

from pydantic import BaseModel, Field


class VectorDocument(BaseModel):
    model_config = {"frozen": True}

    id: str
    text: str
    metadata: dict[str, str] = Field(default_factory=dict)


class SearchResult(BaseModel):
    model_config = {"frozen": True}

    document: VectorDocument
    score: float = Field(..., ge=0.0, le=1.0)


@runtime_checkable
class VectorStore(Protocol):
    async def index(self, collection: str, documents: list[VectorDocument]) -> None: ...

    async def search(self, collection: str, query: str, *, k: int = 5) -> list[SearchResult]: ...

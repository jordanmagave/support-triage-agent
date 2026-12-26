"""Provider-agnostic LLM contract.

In production one adapter talks to Claude and another to Gemini on Vertex AI;
nodes depend only on this Protocol, so tests inject a scripted fake.
"""

from __future__ import annotations

from typing import Protocol, TypeVar, runtime_checkable

from pydantic import BaseModel

ModelT = TypeVar("ModelT", bound=BaseModel)


@runtime_checkable
class LLM(Protocol):
    async def structured(self, *, system: str, user: str, schema: type[ModelT]) -> ModelT:
        """Call the model forcing output that validates against ``schema``."""
        ...

    async def complete(self, *, system: str, user: str) -> str:
        """Free-text generation."""
        ...

from __future__ import annotations

from pydantic import BaseModel

from support_triage.ports.llm import ModelT


class ScriptedLLM:
    """Deterministic LLM: returns what the test scripted, or raises ``error``."""

    def __init__(
        self,
        *,
        structured_reply: BaseModel | None = None,
        text_reply: str = "",
        error: Exception | None = None,
    ) -> None:
        self._structured = structured_reply
        self._text = text_reply
        self._error = error
        self.calls: list[tuple[str, str]] = []

    async def structured(self, *, system: str, user: str, schema: type[ModelT]) -> ModelT:
        self.calls.append((system, user))
        if self._error is not None:
            raise self._error
        if not isinstance(self._structured, schema):
            raise AssertionError(f"ScriptedLLM has {type(self._structured)!r}, expected {schema!r}.")
        return self._structured

    async def complete(self, *, system: str, user: str) -> str:
        self.calls.append((system, user))
        if self._error is not None:
            raise self._error
        return self._text

from __future__ import annotations

from support_triage.ports.vector_store import SearchResult, VectorDocument


class KeywordVectorStore:
    """Per-collection in-memory index ranked by Jaccard overlap of tokens.

    Deterministic and embedding-free, and it keeps ``score`` within ``[0, 1]``
    as the port requires.
    """

    def __init__(self) -> None:
        self._collections: dict[str, dict[str, VectorDocument]] = {}

    async def index(self, collection: str, documents: list[VectorDocument]) -> None:
        corpus = self._collections.setdefault(collection, {})
        for document in documents:
            corpus[document.id] = document

    async def search(self, collection: str, query: str, *, k: int = 5) -> list[SearchResult]:
        terms = set(query.lower().split())
        results = []
        for document in self._collections.get(collection, {}).values():
            target = set(document.text.lower().split())
            union = terms | target
            score = len(terms & target) / len(union) if union else 0.0
            results.append(SearchResult(document=document, score=score))
        results.sort(key=lambda r: r.score, reverse=True)
        return results[:k]

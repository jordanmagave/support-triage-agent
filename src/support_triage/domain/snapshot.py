"""Snapshot of what the AI proposed, so we can measure how often people change it.

When the agent opens a ticket it also writes a **marked comment** with its
initial proposal (request type, subject, category, level, SLA, plan summary).
At Deliberation, the final state chosen by the consultant is compared with that
snapshot. The result is an observational signal, *proposal changed*, which is
the honest metric for an assistant that suggests and never decides: if people
override the classification half the time, the prompt or the catalog is wrong.

The comment starts with a unique prefix so it can be found among the others;
the payload is compact JSON on the same line. Pure module: serialise, parse,
compare. Reading and writing comments belongs to the callers.
"""

from __future__ import annotations

import json
import logging

from pydantic import BaseModel, Field, ValidationError

from support_triage.domain.catalog import Category, Level

logger = logging.getLogger(__name__)

SNAPSHOT_PREFIX = "[ai-snapshot]"
DIFF_EMITTED_PREFIX = "[diff-emitted]"


class AIProposal(BaseModel):
    model_config = {"frozen": True}

    request_type_id: int = Field(..., ge=0)
    subject: str = Field(..., min_length=1)
    category: Category
    level: Level
    sla_hours: int = Field(..., gt=0)
    plan_summary: str | None = None


def format_marker(proposal: AIProposal) -> str:
    payload = proposal.model_dump(mode="json")
    return f"{SNAPSHOT_PREFIX} {json.dumps(payload, ensure_ascii=False, separators=(',', ':'))}"


def extract_snapshot(comments: list[str]) -> AIProposal | None:
    """Return the first snapshot found, or ``None``.

    A malformed snapshot counts as missing rather than raising: the diff is
    best-effort and must never block a ticket. If there is more than one, the
    first wins; later ones would be rewrites.
    """
    for text in comments:
        if not text.startswith(SNAPSHOT_PREFIX):
            continue
        raw = text[len(SNAPSHOT_PREFIX) :].strip()
        try:
            return AIProposal.model_validate(json.loads(raw))
        except (json.JSONDecodeError, ValidationError) as exc:
            logger.warning("Ignoring malformed snapshot: %r", exc)
            return None
    return None


def diff_already_emitted(comments: list[str]) -> bool:
    return any(c.startswith(DIFF_EMITTED_PREFIX) for c in comments)


def diff_emitted_marker() -> str:
    """Idempotency lock comment: the diff event is emitted once per ticket."""
    return f"{DIFF_EMITTED_PREFIX} observational signal recorded"


def compare(
    proposal: AIProposal, *, final_request_type_id: int, final_subject: str
) -> tuple[bool, list[str]]:
    """Compare categorical fields only.

    Free text (AI plan versus the consultant's solution) is deliberately left
    out of the signal: it differs almost always and would drown it in noise.
    """
    changed: list[str] = []
    if proposal.request_type_id != final_request_type_id:
        changed.append("request_type_id")
    if proposal.subject != final_subject:
        changed.append("subject")
    return bool(changed), changed

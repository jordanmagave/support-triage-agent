"""The support pipeline as a state machine, plus the NPS outcome rule.

Moving tickets is the CRM adapter's job; which moves are legal, and how a
satisfaction score decides the outcome, is domain logic and lives here.
"""

from __future__ import annotations

from enum import StrEnum

NPS_SUCCESS_THRESHOLD: int = 6
"""Scores STRICTLY above this close the ticket as WON."""

NPS_MIN, NPS_MAX = 0, 10


class Stage(StrEnum):
    REGISTERED = "Registered"
    ANALYSIS = "Analysis"
    N1 = "N1"
    N2 = "N2"
    N3 = "N3"
    DELIBERATION = "Deliberation"
    RESPONSE = "Response"
    FEEDBACK = "Feedback"
    WON = "Won"
    LOST = "Lost"


ESCALATION_STAGES: frozenset[Stage] = frozenset({Stage.N1, Stage.N2, Stage.N3})
TERMINAL_STAGES: frozenset[Stage] = frozenset({Stage.WON, Stage.LOST})

# Analysis can escalate to any level; a level can only escalate upwards; every
# level converges on Deliberation, which runs to Feedback and then WON/LOST.
TRANSITIONS: dict[Stage, frozenset[Stage]] = {
    Stage.REGISTERED: frozenset({Stage.ANALYSIS}),
    Stage.ANALYSIS: frozenset({Stage.N1, Stage.N2, Stage.N3}),
    Stage.N1: frozenset({Stage.N2, Stage.N3, Stage.DELIBERATION}),
    Stage.N2: frozenset({Stage.N3, Stage.DELIBERATION}),
    Stage.N3: frozenset({Stage.DELIBERATION}),
    Stage.DELIBERATION: frozenset({Stage.RESPONSE}),
    Stage.RESPONSE: frozenset({Stage.FEEDBACK}),
    Stage.FEEDBACK: frozenset({Stage.WON, Stage.LOST}),
    Stage.WON: frozenset(),
    Stage.LOST: frozenset(),
}


def can_transition(origin: Stage, target: Stage) -> bool:
    return target in TRANSITIONS[origin]


def validate_nps(score: int) -> int:
    if not NPS_MIN <= score <= NPS_MAX:
        raise ValueError(f"NPS outside [{NPS_MIN}, {NPS_MAX}]: {score}")
    return score


def outcome_from_nps(score: int) -> Stage:
    validate_nps(score)
    return Stage.WON if score > NPS_SUCCESS_THRESHOLD else Stage.LOST

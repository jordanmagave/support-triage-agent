import pytest

from support_triage.domain.pipeline import Stage, can_transition, outcome_from_nps, validate_nps


@pytest.mark.parametrize(
    ("origin", "target"),
    [
        (Stage.REGISTERED, Stage.ANALYSIS),
        (Stage.ANALYSIS, Stage.N1),
        (Stage.ANALYSIS, Stage.N2),
        (Stage.ANALYSIS, Stage.N3),
        (Stage.N1, Stage.N2),
        (Stage.N2, Stage.DELIBERATION),
        (Stage.DELIBERATION, Stage.RESPONSE),
        (Stage.RESPONSE, Stage.FEEDBACK),
        (Stage.FEEDBACK, Stage.WON),
        (Stage.FEEDBACK, Stage.LOST),
    ],
)
def test_valid_transitions(origin: Stage, target: Stage) -> None:
    assert can_transition(origin, target) is True


@pytest.mark.parametrize(
    ("origin", "target"),
    [
        (Stage.REGISTERED, Stage.WON),
        (Stage.ANALYSIS, Stage.RESPONSE),
        (Stage.N3, Stage.N1),  # escalation only goes up
        (Stage.FEEDBACK, Stage.ANALYSIS),
        (Stage.WON, Stage.LOST),
        (Stage.LOST, Stage.WON),
    ],
)
def test_invalid_transitions(origin: Stage, target: Stage) -> None:
    assert can_transition(origin, target) is False


@pytest.mark.parametrize("score", [7, 8, 9, 10])
def test_nps_above_six_is_won(score: int) -> None:
    assert outcome_from_nps(score) is Stage.WON


@pytest.mark.parametrize("score", [0, 3, 5, 6])
def test_nps_up_to_six_is_lost(score: int) -> None:
    assert outcome_from_nps(score) is Stage.LOST


@pytest.mark.parametrize("score", [-1, 11, 100])
def test_nps_outside_the_scale_raises(score: int) -> None:
    with pytest.raises(ValueError):
        validate_nps(score)

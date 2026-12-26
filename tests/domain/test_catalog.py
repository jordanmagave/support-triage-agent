import pytest

from support_triage.domain.catalog import (
    CATALOG,
    GENERAL_TRIAGE_ID,
    Category,
    Level,
    get_request_type,
)


def test_general_triage_exists_and_always_goes_to_a_person() -> None:
    triage = CATALOG[GENERAL_TRIAGE_ID]

    assert triage.category is Category.TRIAGE
    assert triage.forces_handoff is True


def test_keys_match_the_ids() -> None:
    assert all(key == entry.id for key, entry in CATALOG.items())


def test_every_category_is_represented() -> None:
    assert {entry.category for entry in CATALOG.values()} == set(Category)


@pytest.mark.parametrize("request_type_id", [5, 14, 15, 16])
def test_safeguarding_and_privacy_cases_force_a_handoff(request_type_id: int) -> None:
    entry = CATALOG[request_type_id]

    assert entry.forces_handoff is True
    assert entry.critical is True


def test_every_n3_is_critical_even_without_forced_handoff() -> None:
    assert all(entry.critical for entry in CATALOG.values() if entry.level is Level.N3)


def test_routine_requests_are_not_critical() -> None:
    assert CATALOG[7].critical is False


def test_raci_flow_reads_left_to_right_by_role() -> None:
    assert CATALOG[7].raci.flow() == "C/R/A/I"


def test_unknown_id_returns_none() -> None:
    assert get_request_type(999) is None

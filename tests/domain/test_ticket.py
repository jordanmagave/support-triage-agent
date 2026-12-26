from datetime import date

import pytest

from support_triage.domain.ticket import make_protocol, make_ticket_title

DAY = date(2026, 5, 26)


def test_protocol_is_zero_padded() -> None:
    assert make_protocol(DAY, 7) == "TKT-20260526-0007"


@pytest.mark.parametrize("sequence", [-1, 10000])
def test_protocol_refuses_a_sequence_outside_four_digits(sequence: int) -> None:
    with pytest.raises(ValueError):
        make_protocol(DAY, sequence)


def test_title_appends_a_slug_of_the_subject() -> None:
    assert make_ticket_title(DAY, 1, "Invoice charged twice") == "TKT-20260526-0001-Invoice-charged-twice"


def test_slug_strips_accents_and_symbols() -> None:
    assert make_ticket_title(DAY, 1, "Cobrança — março!") == "TKT-20260526-0001-Cobranca-marco"


def test_slug_is_capped_at_sixty_characters() -> None:
    title = make_ticket_title(DAY, 1, "word " * 40)

    assert len(title.removeprefix("TKT-20260526-0001-")) <= 60


@pytest.mark.parametrize("subject", [None, "", "!!!"])
def test_title_without_a_usable_subject_is_the_bare_protocol(subject: str | None) -> None:
    assert make_ticket_title(DAY, 1, subject) == "TKT-20260526-0001"

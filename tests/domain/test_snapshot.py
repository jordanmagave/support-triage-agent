from support_triage.domain.catalog import Category, Level
from support_triage.domain.snapshot import (
    AIProposal,
    compare,
    diff_already_emitted,
    diff_emitted_marker,
    extract_snapshot,
    format_marker,
)


def proposal(**override: object) -> AIProposal:
    base: dict[str, object] = {
        "request_type_id": 7,
        "subject": "Invoice charged twice",
        "category": Category.FINANCIAL,
        "level": Level.N2,
        "sla_hours": 48,
        "plan_summary": "1. Check the contract. 2. Ask finance.",
    }
    base.update(override)
    return AIProposal.model_validate(base)


def test_marker_has_the_prefix_and_compact_json() -> None:
    text = format_marker(proposal())

    assert text.startswith("[ai-snapshot] {")
    assert ", " not in text.split(" ", 1)[1]


def test_round_trip() -> None:
    original = proposal()

    assert extract_snapshot([format_marker(original)]) == original


def test_skips_comments_without_the_prefix() -> None:
    original = proposal()
    comments = ["A consultant's note.", "[response-sent] done", format_marker(original), "Later note."]

    assert extract_snapshot(comments) == original


def test_no_snapshot_returns_none() -> None:
    assert extract_snapshot([]) is None
    assert extract_snapshot(["no prefix", "[other] foo"]) is None


def test_malformed_json_returns_none() -> None:
    assert extract_snapshot(["[ai-snapshot] not-json"]) is None


def test_incomplete_payload_returns_none() -> None:
    assert extract_snapshot(['[ai-snapshot] {"request_type_id": 7}']) is None


def test_the_first_snapshot_wins() -> None:
    first, second = proposal(request_type_id=7), proposal(request_type_id=9)

    assert extract_snapshot([format_marker(first), format_marker(second)]) == first


def test_diff_marker_is_detected() -> None:
    assert diff_already_emitted([diff_emitted_marker()]) is True
    assert diff_already_emitted(["[ai-snapshot] {...}", "plain"]) is False


def test_compare_without_changes() -> None:
    p = proposal()

    assert compare(p, final_request_type_id=p.request_type_id, final_subject=p.subject) == (False, [])


def test_compare_with_a_changed_type() -> None:
    p = proposal()

    assert compare(p, final_request_type_id=9, final_subject=p.subject) == (True, ["request_type_id"])


def test_compare_with_a_changed_subject() -> None:
    p = proposal()

    assert compare(p, final_request_type_id=p.request_type_id, final_subject="Other") == (True, ["subject"])


def test_compare_with_both_changed() -> None:
    changed, fields = compare(proposal(), final_request_type_id=9, final_subject="Other")

    assert changed is True
    assert set(fields) == {"request_type_id", "subject"}

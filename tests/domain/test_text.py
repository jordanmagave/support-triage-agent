import pytest

from support_triage.domain.text import markdown_to_plain


class TestMarkers:
    def test_removes_headers_keeping_text(self) -> None:
        assert markdown_to_plain("# Plan\n## Steps\n### Detail") == "Plan\nSteps\nDetail"

    def test_removes_bold_and_italics(self) -> None:
        text = "**urgent** and *now* and __strong__ and _soft_"
        assert markdown_to_plain(text) == "urgent and now and strong and soft"

    def test_keeps_bullets_at_line_start(self) -> None:
        text = "- first\n- second\n* third"
        assert markdown_to_plain(text) == text

    def test_italics_do_not_eat_a_bullet(self) -> None:
        assert markdown_to_plain("* item *highlight* end") == "* item highlight end"

    def test_keeps_snake_case_identifiers(self) -> None:
        assert markdown_to_plain("see request_type_id") == "see request_type_id"

    def test_removes_inline_code(self) -> None:
        assert markdown_to_plain("run `kubectl get pods` now") == "run kubectl get pods now"

    def test_removes_horizontal_rules(self) -> None:
        assert markdown_to_plain("before\n---\nafter\n***\nend") == "before\n\nafter\n\nend"

    def test_turns_a_link_into_text_and_url(self) -> None:
        assert markdown_to_plain("see [manual](https://x.test/m)") == "see manual (https://x.test/m)"


class TestStructure:
    def test_keeps_line_breaks(self) -> None:
        assert markdown_to_plain("a\n\nb") == "a\n\nb"

    def test_keeps_emoji(self) -> None:
        assert markdown_to_plain("**Note** ⚠️ done ✅") == "Note ⚠️ done ✅"

    def test_keeps_numbered_steps(self) -> None:
        text = "1. open\n2. move\n3. close"
        assert markdown_to_plain(text) == text

    def test_empty_input(self) -> None:
        assert markdown_to_plain("") == ""


def test_a_realistic_plan() -> None:
    text = (
        "# Suggested plan: bullying (N3 | SLA 72h)\n"
        "---\n"
        "## Initial note\n"
        "The documents cover this case **partially**.\n\n"
        "## Steps\n"
        "1. Welcome the student with the *school psychologist*.\n"
        "2. Invite the `guardians` to a meeting.\n"
        "3. See the [protocol](https://example.org/protocol).\n"
    )
    expected = (
        "Suggested plan: bullying (N3 | SLA 72h)\n"
        "\n"
        "Initial note\n"
        "The documents cover this case partially.\n\n"
        "Steps\n"
        "1. Welcome the student with the school psychologist.\n"
        "2. Invite the guardians to a meeting.\n"
        "3. See the protocol (https://example.org/protocol).\n"
    )
    assert markdown_to_plain(text) == expected


@pytest.mark.parametrize(
    ("text", "expected"),
    [("**a**", "a"), ("*a*", "a"), ("`a`", "a"), ("# a", "a"), ("###### a", "a"), ("[a](b)", "a (b)")],
)
def test_minimal_cases(text: str, expected: str) -> None:
    assert markdown_to_plain(text) == expected

import pytest

from support_triage import demo


async def test_the_demo_runs_end_to_end(capsys: pytest.CaptureFixture[str]) -> None:
    await demo.main()

    out = capsys.readouterr().out
    assert "TKT-" in out
    assert "Financial | N2 | SLA 48h" in out
    assert "[ai-snapshot]" in out

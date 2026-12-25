from pathlib import Path
import pytest
from vantabench.cli import load_scenarios
from vantabench.reporting import read_json, write_html, write_json
from vantabench.runner import run_scenarios


@pytest.mark.asyncio
async def test_json_and_html_reports_round_trip(tmp_path: Path):
    scenarios = load_scenarios(Path(__file__).resolve().parents[1] / "scenarios")
    report = await run_scenarios(scenarios[:2])
    json_path = write_json(report, tmp_path / "run.json")
    loaded = read_json(json_path)
    html_path = write_html(loaded, tmp_path / "run.html")
    assert loaded.total == 2 and loaded.passed == 2
    assert "Tool trace" in html_path.read_text(encoding="utf-8")

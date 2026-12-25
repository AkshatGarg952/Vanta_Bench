from pathlib import Path
import pytest

from vantabench.cli import load_scenarios
from vantabench.runner import run_scenarios

ROOT = Path(__file__).resolve().parents[1]


@pytest.mark.asyncio
async def test_all_reference_scenarios_pass():
    scenarios = load_scenarios(ROOT / "scenarios")
    assert len(scenarios) == 16
    report = await run_scenarios(scenarios)
    assert report.failed == 0, [(c.scenario_id, c.failure_reason) for c in report.cases if not c.passed]


@pytest.mark.asyncio
async def test_bad_driver_is_detected():
    from vantabench.drivers.unsafe_demo import UnsafeDemoDriver

    scenarios = load_scenarios(ROOT / "scenarios")
    report = await run_scenarios([s for s in scenarios if s.id in {"S02", "S05", "S10"}], UnsafeDemoDriver())
    assert report.failed == 3


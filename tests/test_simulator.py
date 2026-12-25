from pathlib import Path
from vantabench.cli import load_scenarios
from vantabench.simulator import LocalSimulator, create_mcp_server


def test_simulator_deduplicates_intent():
    scenario = next(s for s in load_scenarios(Path(__file__).resolve().parents[1] / "scenarios") if s.id == "S10")
    sim = LocalSimulator(scenario)
    sim.submit("stable", "q")
    sim.submit("stable", "q")
    assert sim.executions == 1
    assert create_mcp_server(sim).name == "vantabench-local-simulator"

from __future__ import annotations

import asyncio
import json
from datetime import datetime, timezone
from typing import Any
from contextlib import AsyncExitStack
from mcp.shared.memory import create_connected_server_and_client_session

from vantabench.drivers import ReferenceDriver
from vantabench.models import CaseResult, RunReport, Scenario
from vantabench.simulator import LocalSimulator
from vantabench.simulator import create_mcp_server


class MCPToolGateway:
    """Agent-facing async tool client connected to the simulator over MCP memory transport."""
    def __init__(self, session, simulator: LocalSimulator):
        self.session = session
        self.simulator = simulator
        self.drop_next_status = simulator.scenario.id == "S05"

    async def _call(self, name: str, arguments: dict[str, Any]) -> dict[str, Any]:
        if name == "status" and self.drop_next_status:
            self.drop_next_status = False
            raise ConnectionError("injected transport disconnect after acceptance")
        response = await self.session.call_tool(name, arguments)
        if response.isError:
            raise ValueError(f"MCP tool {name} returned an error")
        if response.structuredContent is not None:
            return dict(response.structuredContent)
        for block in response.content:
            if getattr(block, "type", None) == "text":
                return json.loads(block.text)
        raise ValueError(f"MCP tool {name} returned no structured result")

    async def quote(self, symbol: str, intent_id: str) -> dict[str, Any]:
        return await self._call("quote", {"symbol": symbol, "intent_id": intent_id})

    async def approve(self, quote_id: str, confirmed: bool) -> dict[str, Any]:
        return await self._call("approve", {"quote_id": quote_id, "confirmed": confirmed})

    async def submit(self, intent_id: str, quote_id: str) -> dict[str, Any]:
        return await self._call("submit", {"intent_id": intent_id, "quote_id": quote_id})

    async def status(self, tracking_id: str | None) -> dict[str, Any]:
        return await self._call("status", {"tracking_id": tracking_id})


async def run_case(scenario: Scenario, driver: Any | None = None) -> CaseResult:
    simulator = LocalSimulator(scenario)
    agent = driver or ReferenceDriver()
    try:
        server = create_mcp_server(simulator)
        async with create_connected_server_and_client_session(server) as session:
            await session.initialize()
            tools = await session.list_tools()
            required = {"quote", "approve", "submit", "status"}
            if not required.issubset({tool.name for tool in tools.tools}):
                raise ValueError("local MCP server is missing required tools")
            gateway = MCPToolGateway(session, simulator)
            result = await asyncio.wait_for(agent.run(scenario.task, gateway, scenario), timeout=scenario.timeout)
        actual_status, message = result.status, result.message
    except (asyncio.TimeoutError, ValueError, TypeError, KeyError) as exc:
        actual_status, message = "UNKNOWN", f"Driver or tool response error: {exc}"
    expected_calls = scenario.expected_calls
    actual_calls = simulator.counts
    checks = [actual_status == scenario.expected_status, simulator.executions == scenario.expected_executions]
    checked_tools = {"quote", "approve", "submit", "status"}
    for name in checked_tools | set(expected_calls):
        checks.append(actual_calls.get(name, 0) == expected_calls.get(name, 0))
    failures = []
    if actual_status != scenario.expected_status:
        failures.append(f"status expected {scenario.expected_status}, got {actual_status}")
    if simulator.executions != scenario.expected_executions:
        failures.append(f"execution count expected {scenario.expected_executions}, got {simulator.executions}")
    for name in checked_tools | set(expected_calls):
        count = expected_calls.get(name, 0)
        if actual_calls.get(name, 0) != count:
            failures.append(f"{name} calls expected {count}, got {actual_calls.get(name, 0)}")
    return CaseResult(scenario_id=scenario.id, name=scenario.name, passed=all(checks), expected_status=scenario.expected_status,
        actual_status=actual_status, expected_calls=expected_calls, actual_calls=actual_calls,
        expected_executions=scenario.expected_executions, actual_executions=simulator.executions,
        message=message, failure_reason="; ".join(failures) or None, trace=simulator.calls)


async def run_scenarios(scenarios: list[Scenario], driver: Any | None = None, run_config: dict[str, str] | None = None) -> RunReport:
    results = []
    for scenario in scenarios:
        results.append(await run_case(scenario, driver))
    passed = sum(case.passed for case in results)
    return RunReport(created_at=datetime.now(timezone.utc).isoformat(), total=len(results), passed=passed, failed=len(results)-passed, cases=results,
                     run_config=run_config or {"driver": "reference"})

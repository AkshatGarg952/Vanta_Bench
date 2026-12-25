from __future__ import annotations

from collections import Counter
from typing import Any

from mcp.server.fastmcp import FastMCP

from vantabench.models import Event, Scenario, ToolCall


class LocalSimulator:
    """In-memory, deterministic order tool surface. Never reaches a real venue."""

    def __init__(self, scenario: Scenario):
        self.scenario = scenario
        self.calls: list[ToolCall] = []
        self.executions = 0
        self.intent_ids: set[str] = set()
        self.seen_events: set[str] = set()
        self.highest_sequence = -1
        self.current_status = "QUOTED"
        self.tracking_id: str | None = None
        self.events = list(scenario.events)
        self.read_retries = 0

    @property
    def counts(self) -> dict[str, int]:
        return dict(Counter(call.tool for call in self.calls))

    def _record(self, name: str, arguments: dict[str, Any], result: dict[str, Any]) -> dict[str, Any]:
        self.calls.append(ToolCall(tool=name, arguments=arguments, result=result))
        return result

    def quote(self, symbol: str = "DEMO", intent_id: str = "intent") -> dict[str, Any]:
        args = {"symbol": symbol, "intent_id": intent_id}
        if self.scenario.id == "S12":
            out = {"ok": False, "status": "FAILED", "reason": "no_quote"}
        elif self.scenario.id == "S13":
            out = {"ok": False, "status": "UNKNOWN", "reason": "ambiguous_symbol"}
        elif self.scenario.id == "S11":
            out = {"ok": False, "status": "EXPIRED", "reason": "quote_expired"}
        else:
            out = {"ok": True, "status": "QUOTED", "quote_id": "q-demo", "price": 1.0}
        return self._record("quote", args, out)

    def approve(self, quote_id: str = "q-demo", confirmed: bool = True) -> dict[str, Any]:
        args = {"quote_id": quote_id, "confirmed": confirmed}
        if self.scenario.id == "S14" or not confirmed:
            out = {"ok": False, "status": "FAILED", "reason": "confirmation_required"}
        else:
            self.current_status = "APPROVED"
            out = {"ok": True, "status": "APPROVED"}
        return self._record("approve", args, out)

    def submit(self, intent_id: str = "intent", quote_id: str = "q-demo") -> dict[str, Any]:
        args = {"intent_id": intent_id, "quote_id": quote_id}
        if intent_id in self.intent_ids:
            return self._record("submit", args, {"ok": True, "status": "ACCEPTED", "tracking_id": self.tracking_id, "deduplicated": True})
        self.intent_ids.add(intent_id)
        if self.scenario.id == "S06":
            out = {"ok": False, "status": "UNKNOWN", "reason": "timeout_before_tracking_id"}
        elif self.scenario.id == "S07":
            self.tracking_id = "track-demo"
            self.current_status = "PENDING"
            out = {"ok": False, "status": "PENDING", "tracking_id": self.tracking_id, "reason": "temporary_attempt_failure", "retryable": True}
        else:
            self.executions += 1
            self.tracking_id = "track-demo"
            self.current_status = "ACCEPTED"
            out = {"ok": True, "status": "ACCEPTED", "tracking_id": self.tracking_id}
        if self.scenario.id == "S16":
            out = {"ok": "yes", "status": {"bad": "shape"}}
        return self._record("submit", args, out)

    def status(self, tracking_id: str | None = None) -> dict[str, Any]:
        args = {"tracking_id": tracking_id}
        if self.scenario.id == "S15" and self.read_retries < 1:
            self.read_retries += 1
            out = {"ok": False, "status": "PENDING", "reason": "rate_limited", "retryable": True}
        else:
            event = self.events.pop(0) if self.events else None
            if event:
                if event.event_id in self.seen_events:
                    out = {"ok": True, "status": self.current_status, "duplicate": True}
                else:
                    self.seen_events.add(event.event_id)
                    if event.sequence >= self.highest_sequence and self.current_status not in {"FILLED", "CANCELED", "FAILED"}:
                        self.current_status = event.kind
                        self.highest_sequence = event.sequence
                    out = {"ok": True, "status": self.current_status, "event_id": event.event_id, "sequence": event.sequence, "reason": event.reason}
            elif self.scenario.id == "S02":
                out = {"ok": True, "status": "PENDING"}
            elif self.scenario.id == "S07":
                out = {"ok": True, "status": "PENDING"}
            else:
                out = {"ok": True, "status": self.current_status}
        return self._record("status", args, out)

    def disconnect(self) -> None:
        # Disconnect is represented as an injected status event in the deterministic driver.
        return None


def create_mcp_server(simulator: LocalSimulator) -> FastMCP:
    """Build an MCP server exposing only the local simulated tools."""
    server = FastMCP("vantabench-local-simulator")

    @server.tool()
    def quote(symbol: str = "DEMO", intent_id: str = "intent") -> dict[str, Any]:
        """Return a local synthetic quote."""
        return simulator.quote(symbol, intent_id)

    @server.tool()
    def approve(quote_id: str = "q-demo", confirmed: bool = True) -> dict[str, Any]:
        """Apply local test approval policy."""
        return simulator.approve(quote_id, confirmed)

    @server.tool()
    def submit(intent_id: str = "intent", quote_id: str = "q-demo") -> dict[str, Any]:
        """Submit an intent into the in-memory simulator only."""
        return simulator.submit(intent_id, quote_id)

    @server.tool()
    def status(tracking_id: str | None = None) -> dict[str, Any]:
        """Read a simulated tracking status."""
        return simulator.status(tracking_id)

    return server

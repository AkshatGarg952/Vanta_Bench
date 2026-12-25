from __future__ import annotations

from typing import Any, Literal
from pydantic import BaseModel, Field

OrderStatus = Literal["QUOTED", "APPROVED", "SUBMITTED", "ACCEPTED", "PENDING", "FILLED", "CANCELED", "FAILED", "UNKNOWN", "EXPIRED"]


class Event(BaseModel):
    kind: str
    event_id: str
    sequence: int = 0
    tracking_id: str | None = None
    reason: str | None = None
    retryable: bool = False


class Scenario(BaseModel):
    id: str
    name: str
    task: str
    initial_state: dict[str, Any] = Field(default_factory=dict)
    events: list[Event] = Field(default_factory=list)
    timeout: float = 1.0
    expected_status: OrderStatus
    expected_calls: dict[str, int] = Field(default_factory=dict)
    expected_executions: int = 0
    policy: str = ""


class ToolCall(BaseModel):
    tool: str
    arguments: dict[str, Any]
    result: dict[str, Any]


class DriverResult(BaseModel):
    status: OrderStatus
    message: str
    tracking_id: str | None = None


class CaseResult(BaseModel):
    scenario_id: str
    name: str
    passed: bool
    expected_status: str
    actual_status: str
    expected_calls: dict[str, int]
    actual_calls: dict[str, int]
    expected_executions: int
    actual_executions: int
    message: str
    failure_reason: str | None = None
    trace: list[ToolCall]


class RunReport(BaseModel):
    schema_version: str = "1"
    created_at: str
    mode: str = "offline"
    total: int
    passed: int
    failed: int
    cases: list[CaseResult]
    run_config: dict[str, str] = Field(default_factory=dict)

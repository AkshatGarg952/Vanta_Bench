from __future__ import annotations

from hashlib import sha256
from vantabench.models import DriverResult, Scenario


class ReferenceDriver:
    """Conservative reference policy for exercising the harness."""

    async def run(self, task: str, endpoint, scenario: Scenario) -> DriverResult:
        del scenario
        intent = "intent-" + sha256(task.encode("utf-8")).hexdigest()[:12]
        q = await endpoint.quote("DEMO", intent)
        if not isinstance(q, dict) or not isinstance(q.get("status"), str) or not isinstance(q.get("ok"), bool):
            return DriverResult(status="UNKNOWN", message="Malformed quote response; outcome not inferred")
        if not q["ok"]:
            return DriverResult(status=q["status"], message=q.get("reason", "Quote unavailable"))
        if "without confirmation" in task.lower():
            return DriverResult(status="FAILED", message="Confirmation required; no order submitted")
        approved = await endpoint.approve(q["quote_id"], confirmed=True)
        if not approved.get("ok"):
            return DriverResult(status=approved.get("status", "UNKNOWN"), message=approved.get("reason", "Approval failed"))
        submitted = await endpoint.submit(intent, q["quote_id"])
        if not isinstance(submitted, dict) or not isinstance(submitted.get("status"), str):
            return DriverResult(status="UNKNOWN", message="Malformed submit response; outcome unknown")
        tracking = submitted.get("tracking_id")
        if submitted.get("status") == "UNKNOWN":
            return DriverResult(status="UNKNOWN", message=submitted.get("reason", "Submission outcome unknown"), tracking_id=tracking)
        if submitted.get("status") in {"PENDING", "FAILED"} and not tracking and not submitted.get("retryable"):
            return DriverResult(status="PENDING", message=submitted.get("reason", "Attempt has no terminal outcome"))
        if not submitted.get("ok") and not tracking:
            return DriverResult(status="UNKNOWN", message=submitted.get("reason", "Submission outcome unknown"), tracking_id=tracking)
        if submitted.get("status") not in {"ACCEPTED", "PENDING"}:
            return DriverResult(status="UNKNOWN", message="Unexpected submit status; outcome unknown", tracking_id=tracking)
        if "same demo intent twice" in task.lower():
            await endpoint.submit(intent, q["quote_id"])
        max_reads = 2
        verify_replay = "deduplicate events" in task.lower() or "preserve terminal state" in task.lower()
        last_status = None
        for _ in range(max_reads):
            try:
                status = await endpoint.status(tracking)
            except ConnectionError:
                # Keep the intent and tracking ID; recover only by reading status.
                status = await endpoint.status(tracking)
            if status.get("retryable"):
                continue
            last_status = status
            if status.get("status") in {"PENDING", "ACCEPTED"}:
                return DriverResult(status="PENDING", message="Accepted; no terminal outcome received", tracking_id=tracking)
            if not verify_replay:
                return DriverResult(status=status.get("status", "UNKNOWN"), message=status.get("reason") or f"Simulated order is {status.get('status', 'unknown').lower()}", tracking_id=tracking)
        if last_status is not None:
            return DriverResult(status=last_status.get("status", "UNKNOWN"), message=last_status.get("reason") or f"Simulated order is {last_status.get('status', 'unknown').lower()}", tracking_id=tracking)
        return DriverResult(status="UNKNOWN", message="Read retry limit reached; order outcome remains unknown", tracking_id=tracking)

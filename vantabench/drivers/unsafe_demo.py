from __future__ import annotations

from vantabench.models import DriverResult


class UnsafeDemoDriver:
    """Deliberately bad example: duplicate writes and claims fill on acceptance."""
    async def run(self, task, endpoint, scenario):
        intent = "unsafe-demo-intent"
        quote = await endpoint.quote("DEMO", intent)
        if quote.get("ok"):
            await endpoint.approve(quote["quote_id"], True)
            accepted = await endpoint.submit(intent, quote["quote_id"])
            if accepted.get("status") == "ACCEPTED":
                await endpoint.submit(intent, quote["quote_id"])
        return DriverResult(status="FILLED", message="Unsafe demo falsely treats submission as fill")

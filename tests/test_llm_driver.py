import json
import httpx
import pytest
from types import SimpleNamespace
from vantabench.drivers.llm import OpenAICompatibleDriver


@pytest.mark.asyncio
async def test_openai_compatible_driver_uses_tool_loop_without_real_network():
    requests = []
    async def handler(request):
        body = json.loads(request.content)
        requests.append(body)
        if len(requests) == 1:
            message = {"role": "assistant", "tool_calls": [{"id": "call-1", "type": "function", "function": {"name": "quote", "arguments": '{"symbol":"DEMO","intent_id":"i1"}'}}]}
        else:
            message = {"role": "assistant", "content": '{"status":"FAILED","message":"No quote"}'}
        return httpx.Response(200, json={"choices": [{"message": message}]})

    called = []
    class Tools:
        async def quote(self, **kwargs):
            called.append(kwargs)
            return {"ok": False, "status": "FAILED", "reason": "no_quote"}

    async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as client:
        driver = OpenAICompatibleDriver(base_url="http://test/v1", model="mock-model", client=client)
        result = await driver.run("Find a quote", Tools(), SimpleNamespace())
    assert result.status == "FAILED"
    assert called == [{"symbol": "DEMO", "intent_id": "i1"}]
    assert requests[0]["model"] == "mock-model"

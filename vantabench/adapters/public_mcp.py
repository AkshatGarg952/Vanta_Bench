from __future__ import annotations

from dataclasses import dataclass
from datetime import timedelta
from typing import Any

from mcp import ClientSession
from mcp.client.streamable_http import streamablehttp_client


@dataclass
class PublicReadOnlyAdapter:
    """Explicit opt-in MCP inspection; tool execution requires server readOnlyHint."""
    endpoint: str
    timeout_seconds: float = 10.0

    def __post_init__(self) -> None:
        if not self.endpoint.startswith("https://"):
            raise ValueError("Public adapter requires an explicit HTTPS endpoint")

    async def inspect(self) -> list[dict[str, Any]]:
        async with streamablehttp_client(self.endpoint, timeout=self.timeout_seconds, sse_read_timeout=self.timeout_seconds) as (read, write, _):
            async with ClientSession(read, write) as session:
                await session.initialize()
                response = await session.list_tools()
                return [{"name": tool.name, "description": tool.description, "input_schema": tool.inputSchema,
                         "read_only": bool(tool.annotations and tool.annotations.readOnlyHint)} for tool in response.tools]

    async def call_read_only(self, name: str, arguments: dict[str, Any]) -> dict[str, Any]:
        """Call a tool only when the server marks its MCP annotation readOnlyHint=true."""
        async with streamablehttp_client(self.endpoint, timeout=self.timeout_seconds, sse_read_timeout=self.timeout_seconds) as (read, write, _):
            async with ClientSession(read, write) as session:
                await session.initialize()
                response = await session.list_tools()
                selected = next((tool for tool in response.tools if tool.name == name), None)
                if selected is None:
                    raise ValueError(f"Tool {name!r} is not exposed by this server")
                if not selected.annotations or selected.annotations.readOnlyHint is not True:
                    raise PermissionError(f"Tool {name!r} is not explicitly annotated read-only")
                result = await session.call_tool(name, arguments, read_timeout_seconds=timedelta(seconds=self.timeout_seconds))
                if result.isError:
                    raise RuntimeError(f"Read-only tool {name!r} returned an MCP error")
                return {"structured_content": result.structuredContent,
                        "content": [getattr(block, "text", "") for block in result.content]}

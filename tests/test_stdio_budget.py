"""Measure the packet delivered through the same stdio interface as an MCP client."""

import asyncio
import json
import sys
from pathlib import Path
from typing import Any

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

from librarian_mcp.context import estimate_tokens


async def query_server(tmp_path: Path) -> None:
    params = StdioServerParameters(
        command=sys.executable,
        args=["-m", "librarian_mcp"],
        env={"HOME": str(tmp_path), "USERPROFILE": str(tmp_path)},
        cwd=str(tmp_path),
    )
    async with stdio_client(params) as (read, write), ClientSession(read, write) as session:
        await session.initialize()

        async def packet(intent: str, budget: int) -> dict[str, Any]:
            result = await session.call_tool("librarian_context", {"intent": intent, "max_tokens": budget})
            assert not result.isError
            response = result.structuredContent
            if response is None:
                response = json.loads(result.content[0].text)
            assert response["token_count"] == estimate_tokens(response["packet"])
            assert response["token_count"] <= budget
            return response

        full = await packet("", 100_000)
        short = await packet("benchmark", 50)
        assert short["sections_included"] == ["r9v2_base.md"]
        assert short["packet"] and full["packet"].startswith(short["packet"])
        assert "Partially truncated" in short["truncation_note"]
        empty = await packet("", 0)
        assert not empty["packet"] and not empty["sections_included"]
        combined = await packet("benchmark", 100_000)
        tight = await packet("benchmark", combined["token_count"] - 1)
        assert tight["truncation_note"]
        assert tight["sections_included"][0] == "r9v2_base.md"


def test_stdio_respects_the_budget_and_preserves_a_base_excerpt(tmp_path: Path) -> None:
    asyncio.run(query_server(tmp_path))

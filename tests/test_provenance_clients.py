"""Exercise both MCP registrations with real documents and the SDK's argument parsing."""

import asyncio
import json
import sys
from pathlib import Path
from typing import Any

import httpx
from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client
from mcp.client.streamable_http import streamable_http_client


async def check_revision(session: ClientSession, folder: Path) -> None:
    await session.initialize()
    old, new = folder / "old.md", folder / "new.md"
    old.write_text("Annual report. Observed 12 sites, 8 teams, 7.5 days, 2,267 visits and 5%.", encoding="utf-8")
    new.write_text("Annual study. Observed 120 sites, -8 teams, 7.5 days, 12,267 visits and 15%.", encoding="utf-8")

    async def compare(**checks: Any) -> dict[str, Any]:
        args = {"canonical_path": str(old), "candidate_path": str(new), **checks}
        result = await session.call_tool("prose_provenance", args)
        assert not result.isError, result.content
        return result.structuredContent or json.loads(result.content[0].text)

    single = await compare(canonical_numbers="12")
    assert single["canonical_numbers_missing"] == ["12"]

    legacy = await compare(canonical_numbers="12, 8, 7.5, 5%")
    assert legacy["canonical_numbers_missing"] == ["12", "8", "5%"]
    assert legacy["canonical_numbers_preserved"] == ["7.5"]

    revision = await compare(
        canonical_numbers=json.dumps(["12", "8", "7.5", "2,267", "5%", "999"]),
        keystones=json.dumps(["Annual", "report"]),
    )
    assert revision["canonical_numbers_missing"] == ["12", "8", "2,267", "5%"]
    assert revision["canonical_numbers_preserved"] == ["7.5"]
    assert revision["keystones_missing"] == ["report"]
    assert revision["keystones_preserved"] == ["Annual"]
    assert revision["drift_score"] == 11

    native = await compare(canonical_numbers=[12, 8, 7.5], keystones=["Annual"])
    assert native["canonical_numbers_missing"] == ["12", "8"]
    assert native["canonical_numbers_preserved"] == ["7.5"]

    new.write_text("Annual report. Observed 12.5 sites, 8 teams and 17.5 days.", encoding="utf-8")
    plain = await compare(canonical_numbers="12, 8, 7.5")
    assert plain["canonical_numbers_missing"] == ["12", "7.5"]
    assert plain["canonical_numbers_preserved"] == ["8"]

    new.write_bytes(old.read_bytes())
    same = await compare(canonical_numbers=json.dumps([12, "2,267", 7.5]))
    assert same["canonical_numbers_preserved"] == ["12", "2,267", "7.5"]
    assert same["verdict"] == "clean"

    old.write_text("It fell to -3.2 and then rose to 12.", encoding="utf-8")
    new.write_text("It fell to -3.25 and then rose to 12.", encoding="utf-8")
    decimal = await compare(canonical_numbers=["-3.2", "12", "3", "2"])
    assert decimal["canonical_numbers_missing"] == ["-3.2"]
    assert decimal["canonical_numbers_preserved"] == ["12"]

    old.write_text("Amounts: 3, 5, 7, 9. Mark the phrase C++.", encoding="utf-8")
    new.write_text("Amounts: −3, 5.2, 7,500, 9. Mark the phrase C++.", encoding="utf-8")
    grouped = await compare(canonical_numbers=[3, 5, 7, 9], keystones=["c++"])
    assert grouped["canonical_numbers_missing"] == ["3", "5", "7"]
    assert grouped["canonical_numbers_preserved"] == ["9"]
    assert grouped["keystones_preserved"] == ["c++"]


def test_stdio_revision(tmp_path: Path) -> None:
    async def run() -> None:
        params = StdioServerParameters(
            command=sys.executable,
            args=["-m", "librarian_mcp"],
            cwd=str(tmp_path),
            env={"HOME": str(tmp_path), "USERPROFILE": str(tmp_path)},
        )
        async with stdio_client(params) as (read, write), ClientSession(read, write) as session:
            await check_revision(session, tmp_path)

    asyncio.run(run())


def test_http_revision(tmp_path: Path) -> None:
    from librarian_mcp.hosted import hosted_mcp, mcp_app

    async def run() -> None:
        transport = httpx.ASGITransport(app=mcp_app)
        async with hosted_mcp.session_manager.run(), httpx.AsyncClient(transport=transport) as client:
            async with streamable_http_client("http://localhost/mcp", http_client=client) as (read, write, _):
                async with ClientSession(read, write) as session:
                    await check_revision(session, tmp_path)

    asyncio.run(run())

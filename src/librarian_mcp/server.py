"""
Librarian MCP Server — v0.2.0 (April 21, 2026)

Five tools exposed via MCP to any capable client:

  1. librarian_context    — intent-aware canonical memory packet (v0.2.0)
  2. prose_provenance     — deterministic drift detection between document versions
  3. record_measurement   — log benchmark measurement to local JSONL
  4. metrics_summary      — per-vendor / per-model aggregation of recorded measurements
  5. opt_in_share         — toggle anonymous sharing flag for metrics

Runtime:
  Uses the FastMCP high-level API from the MCP Python SDK (v1.6+).
  Run: `python -m librarian_mcp` or `librarian-mcp`
"""

from __future__ import annotations

import json
from typing import Annotated, Any, Optional

from mcp.server.fastmcp import FastMCP

from librarian_mcp.context import build_packet, log_context_query
from librarian_mcp.metrics import opt_in_share as _opt_in_share
from librarian_mcp.metrics import record_measurement as _record_measurement
from librarian_mcp.metrics import summary as _metrics_summary
from librarian_mcp.provenance import prose_provenance

mcp = FastMCP(
    "librarian-mcp",
    instructions=(
        "Pre-curated canonical memory + prose/code provenance checking + benchmark metrics. "
        "Five tools: librarian_context (intent-aware memory), prose_provenance (drift detection), "
        "record_measurement / metrics_summary / opt_in_share (benchmark tracking). "
        "v0.2.0"
    ),
)


# ─── TOOL 1: LIBRARIAN CONTEXT (v0.2.0) ─────────────────────────────────────


@mcp.tool()
def librarian_context(
    intent: Annotated[
        str,
        'Intent string or JSON list. Options: "" (base only), "canonical", '
        '"outreach", "architecture", "founder_voice", "benchmark", "operational". '
        'Pass a JSON array for union: \'["benchmark", "founder_voice"]\'',
    ] = "",
    max_tokens: Annotated[int, "Maximum token budget for the memory packet (default 16000)"] = 16_000,
) -> dict[str, Any]:
    """Load the canonical memory packet for a specific intent.

    Returns a curated markdown packet assembled from the preload directory,
    scoped to the requested intent. Supports single intent strings and
    JSON-encoded lists for union queries. Enforces token budget with
    priority-based truncation.

    Returns: packet (markdown), sections_included (file paths), token_count,
    source_version (git SHA), truncation_note (if any files were removed).
    """
    parsed_intent: str | list[str] = intent
    if intent.startswith("["):
        try:
            parsed_intent = json.loads(intent)
        except json.JSONDecodeError:
            pass

    result = build_packet(intent=parsed_intent, max_tokens=max_tokens)
    log_context_query(parsed_intent, result["token_count"])
    return result


# ─── TOOL 2: PROSE PROVENANCE ────────────────────────────────────────────────


mcp.add_tool(prose_provenance)


# ─── TOOL 3: RECORD MEASUREMENT ─────────────────────────────────────────────


@mcp.tool()
def record_measurement(
    session_id: Annotated[str, "Session identifier for this benchmark run"],
    vendor: Annotated[str, "Vendor name: anthropic, google, openai, perplexity, etc."],
    model: Annotated[str, "Model identifier, e.g. claude-haiku-4-5-20251001"],
    condition: Annotated[str, "Test condition: HOT (with librarian) or COLD (without)"],
    question_id: Annotated[str, "Question identifier from the benchmark bank"],
    correct: Annotated[bool, "Whether the answer was graded correct"],
    input_tokens: Annotated[int, "Input tokens consumed"],
    output_tokens: Annotated[int, "Output tokens generated"],
    cost_usd: Annotated[float, "Cost in USD for this call"],
    latency_s: Annotated[float, "Latency in seconds for this call"],
) -> dict[str, Any]:
    """Record a single benchmark measurement to the local JSONL metrics file.

    Appends one line to ~/.librarian-mcp/metrics.jsonl. Used by benchmark
    harnesses (R10 cross-vendor, Eyewitness) to track accuracy and cost.
    """
    _record_measurement(
        session_id=session_id,
        vendor=vendor,
        model=model,
        condition=condition,
        question_id=question_id,
        correct=correct,
        input_tokens=input_tokens,
        output_tokens=output_tokens,
        cost_usd=cost_usd,
        latency_s=latency_s,
    )
    return {"status": "recorded", "session_id": session_id, "question_id": question_id}


# ─── TOOL 4: METRICS SUMMARY ────────────────────────────────────────────────


@mcp.tool()
def metrics_summary(
    since_timestamp: Annotated[
        Optional[str],
        "ISO timestamp to filter from (inclusive). Omit for all-time summary.",
    ] = None,
) -> dict[str, Any]:
    """Return per-vendor and per-model aggregation of all recorded measurements.

    Reads ~/.librarian-mcp/metrics.jsonl and computes accuracy, cost savings,
    and cache hit rate broken down by vendor and model.
    """
    return _metrics_summary(since_timestamp=since_timestamp)


# ─── TOOL 5: OPT-IN SHARE ───────────────────────────────────────────────────


@mcp.tool()
def opt_in_share(
    enabled: Annotated[bool, "True to enable anonymous sharing, False to disable"] = True,
) -> dict[str, Any]:
    """Toggle anonymous metrics sharing. Default is OFF.

    When enabled, summary data may be shared to a commons dashboard in a
    future release. The POST endpoint is not yet implemented (deferred to K425).
    """
    return _opt_in_share(enabled=enabled)


# ─── CLI ENTRY POINT ─────────────────────────────────────────────────────────


def main() -> None:
    """Run the Librarian MCP server on stdio transport."""
    mcp.run(transport="stdio")


if __name__ == "__main__":
    main()

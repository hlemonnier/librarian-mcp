"""
Hosted HTTP entrypoint for librarian-mcp on Cloud Run.

Exposes two read-only tools (librarian_context, prose_provenance) via
streamable-http MCP transport.  Record/metrics/opt-in tools are intentionally
excluded from the hosted surface (local-only via pip).

Rate limiting: 60 req/min/IP via sliding-window middleware.
Logging: structured JSON (referrer, user-agent, tool, latency).

Usage:
    python -m librarian_mcp.hosted          # local dev
    gunicorn librarian_mcp.hosted:app       # production (Cloud Run)

Environment:
    PORT            — listen port (default 8080, Cloud Run sets this)
    RATE_LIMIT      — requests/min/IP (default 60)
"""

from __future__ import annotations

import json
import logging
import os
import time
from collections import defaultdict
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Annotated, Any

from mcp.server.fastmcp import FastMCP
from mcp.server.transport_security import TransportSecuritySettings
from starlette.applications import Starlette
from starlette.middleware import Middleware
from starlette.middleware.base import BaseHTTPMiddleware, RequestResponseEndpoint
from starlette.requests import Request
from starlette.responses import FileResponse, HTMLResponse, JSONResponse, Response
from starlette.routing import Mount, Route
from starlette.staticfiles import StaticFiles

from librarian_mcp.context import build_packet, log_context_query
from librarian_mcp.provenance import prose_provenance

logger = logging.getLogger("librarian-hosted")
logging.basicConfig(
    level=logging.INFO,
    format='{"time":"%(asctime)s","level":"%(levelname)s","msg":"%(message)s"}',
)

PORT = int(os.environ.get("PORT", "8080"))
RATE_LIMIT = int(os.environ.get("RATE_LIMIT", "60"))

# ─── Rate limiter (sliding window per IP) ────────────────────────────────────

_request_log: dict[str, list[float]] = defaultdict(list)


class RateLimitMiddleware(BaseHTTPMiddleware):
    async def dispatch(self, request: Request, call_next: RequestResponseEndpoint) -> Response:
        forwarded = request.headers.get("x-forwarded-for", "")
        client_ip = (
            forwarded.split(",")[0].strip() if forwarded else (request.client.host if request.client else "unknown")
        )
        now = time.time()
        window = _request_log[client_ip]
        cutoff = now - 60.0
        _request_log[client_ip] = [t for t in window if t > cutoff]

        if len(_request_log[client_ip]) >= RATE_LIMIT:
            return JSONResponse(
                {"error": "rate_limited", "retry_after_seconds": 60},
                status_code=429,
                headers={"Retry-After": "60"},
            )
        _request_log[client_ip].append(now)
        return await call_next(request)


# ─── Referrer/UA logging middleware ───────────────────────────────────────────

class RequestLogMiddleware(BaseHTTPMiddleware):
    async def dispatch(self, request: Request, call_next: RequestResponseEndpoint) -> Response:
        start = time.time()
        response = await call_next(request)
        elapsed = time.time() - start
        forwarded = request.headers.get("x-forwarded-for", "")
        real_ip = (
            forwarded.split(",")[0].strip() if forwarded else (request.client.host if request.client else "unknown")
        )
        logger.info(json.dumps({
            "path": str(request.url.path),
            "method": request.method,
            "referrer": request.headers.get("referer", ""),
            "user_agent": request.headers.get("user-agent", ""),
            "client_ip": real_ip,
            "status": response.status_code,
            "latency_ms": round(elapsed * 1000, 1),
        }))
        return response


# ─── Hosted MCP server (read-only subset) ────────────────────────────────────

hosted_mcp = FastMCP(
    "librarian-mcp-hosted",
    stateless_http=True,
    host="0.0.0.0",
    port=PORT,
    transport_security=TransportSecuritySettings(
        enable_dns_rebinding_protection=False,
    ),
    instructions=(
        "Hosted read-only Librarian MCP endpoint. "
        "Two tools: librarian_context (intent-aware canonical memory) and "
        "prose_provenance (drift detection). "
        "Romulator 9000 — Chapter 1: The Librarian — v0.2.0"
    ),
)


@hosted_mcp.tool()
def librarian_context(
    intent: Annotated[
        str,
        'Intent string or JSON list. Options: "" (base only), "canonical", '
        '"outreach", "architecture", "founder_voice", "benchmark", "operational". '
        'Pass a JSON array for union: \'["benchmark", "founder_voice"]\'',
    ] = "",
    max_tokens: Annotated[int, "Maximum token budget for the memory packet (default 16000)"] = 16_000,
) -> dict[str, Any]:
    """Load the canonical memory packet for a specific intent."""
    parsed_intent: str | list[str] = intent
    if intent.startswith("["):
        try:
            parsed_intent = json.loads(intent)
        except json.JSONDecodeError:
            pass
    result = build_packet(intent=parsed_intent, max_tokens=max_tokens)
    log_context_query(parsed_intent, result["token_count"])
    return result


hosted_mcp.add_tool(prose_provenance)


# ─── REST API for the web playground ──────────────────────────────────────────

async def playground_api(request: Request) -> JSONResponse:
    """POST /api/playground — accepts pasted canonical content, returns a memory packet."""
    try:
        body = await request.json()
    except Exception:
        return JSONResponse({"error": "Invalid JSON body"}, status_code=400)

    intent = body.get("intent", "")
    max_tokens = body.get("max_tokens", 16000)
    result = build_packet(intent=intent, max_tokens=max_tokens)
    return JSONResponse(result)


async def health(request: Request) -> JSONResponse:
    return JSONResponse({"status": "ok", "version": "v0.2.0", "chapter": "The Librarian"})


# ─── Static landing page ─────────────────────────────────────────────────────

HOSTED_DIR = Path(__file__).resolve().parent.parent.parent / "hosted"


async def landing_page(request: Request) -> Response:
    index_path = HOSTED_DIR / "index.html"
    if index_path.exists():
        return FileResponse(index_path, media_type="text/html")
    return HTMLResponse("<h1>Librarian MCP</h1><p>Landing page not built yet.</p>")


# ─── Starlette app assembly ──────────────────────────────────────────────────

mcp_app = hosted_mcp.streamable_http_app()


@asynccontextmanager
async def lifespan(app: Starlette) -> AsyncIterator[None]:
    async with hosted_mcp.session_manager.run():
        yield


routes = [
    Route("/", landing_page),
    Route("/health", health),
    Route("/api/playground", playground_api, methods=["POST"]),
    Mount("/mcp", app=mcp_app),
]

if HOSTED_DIR.exists() and (HOSTED_DIR / "static").exists():
    routes.append(Mount("/static", StaticFiles(directory=str(HOSTED_DIR / "static")), name="static"))

app = Starlette(
    routes=routes,
    lifespan=lifespan,
    middleware=[
        Middleware(RequestLogMiddleware),
        Middleware(RateLimitMiddleware),
    ],
)


def main() -> None:
    """Run the hosted server (dev mode)."""
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=PORT, log_level="info")


if __name__ == "__main__":
    main()

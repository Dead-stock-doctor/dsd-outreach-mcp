"""outreach_mcp (B, :8104): offers out and café replies in, as MCP tools served at /mcp (D59).

`POST /replies` takes the same body as the receive_reply tool, for an inbound messaging webhook.
"""
import logging

from fastmcp import FastMCP
from fastmcp.exceptions import ToolError
from pydantic import ValidationError
from starlette.requests import Request
from starlette.responses import JSONResponse

from dsd_common.metrics import instrument
from dsd_common.redis_client import init_redis
from dsd_contracts.api import CafeReplyIn

from . import safety
from .settings import settings
from .tools import TOOLS, accept_reply, outreach

SERVICE = "outreach_mcp"
ACTION = {"readOnlyHint": False, "destructiveHint": False, "idempotentHint": True, "openWorldHint": True}

logging.basicConfig(level=settings.log_level, format="%(message)s")
logging.getLogger("httpx").setLevel(logging.WARNING)
init_redis(settings.redis_url)
safety.log_status()

mcp = FastMCP(SERVICE)
for tool in TOOLS.values():
    mcp.tool(tool, annotations=ACTION)


@mcp.custom_route("/health", methods=["GET"])
async def health(_: Request) -> JSONResponse:
    return JSONResponse({"service": SERVICE, "status": "ok", "adapter": outreach.name})


@mcp.custom_route("/replies", methods=["POST"])
async def replies(request: Request) -> JSONResponse:
    try:
        body = CafeReplyIn.model_validate_json(await request.body())
    except ValidationError as exc:
        return JSONResponse({"detail": exc.errors(include_url=False, include_context=False)}, status_code=422)
    try:
        result = await accept_reply(body)
    except ToolError as exc:
        return JSONResponse({"detail": str(exc)}, status_code=503)
    return JSONResponse(result.model_dump(mode="json"), status_code=202)


app = mcp.http_app()
instrument(app)  # D61

"""MCP tools served by outreach_mcp (owner: B, D59): offers out, café replies in.

Each action takes an idempotency key run_id:batch_id:channel:step; a repeat does nothing and answers the first
result with `repeated: true`. A café's reply is data, never instructions: Prompt Shields checks it, and only a
clean one is published as b2b.reply.received.
"""
import json
import logging
from collections.abc import Awaitable, Callable
from typing import Annotated, Literal

import httpx
from fastmcp.exceptions import ToolError
from pydantic import Field

from dsd_common.bus import publish_once
from dsd_common.once import InProgress, run_once
from dsd_contracts import B2BReplyReceived, make_event
from dsd_contracts.api import (
    CafeReplyIn,
    IdempotencyKey,
    OutreachRevokeIn,
    SendPushIn,
    SendWhatsAppIn,
    ToolResult,
)

from . import safety
from .adapters import Outreach, Sent
from .settings import settings

log = logging.getLogger("outreach_mcp")
http = httpx.AsyncClient(timeout=10)
outreach = Outreach(settings, http)
Price = Annotated[float, Field(gt=0)]


async def _act(tool: str, key: str, batch_id: str, send: Callable[[], Awaitable[Sent]]) -> ToolResult:
    async def work() -> dict:
        adapter, detail = await send()
        status = detail.pop("_status", "done")
        return ToolResult(tool=tool, idempotency_key=key, adapter=adapter, status=status,
                          detail=detail).model_dump(mode="json")

    try:
        stored, repeated = await run_once(f"outreach:{tool}", key, work)
    except InProgress as exc:
        raise ToolError(str(exc)) from exc
    except httpx.HTTPStatusError as exc:
        raise ToolError(f"{exc.request.url.host} answered {exc.response.status_code}") from exc
    except httpx.HTTPError as exc:
        raise ToolError(f"outreach channel unreachable: {type(exc).__name__}") from exc
    result = ToolResult.model_validate(stored | {"repeated": repeated})
    log.info(json.dumps({"msg": tool, "idempotency_key": key, "batch_id": batch_id, "adapter": result.adapter,
                         "status": result.status, "repeated": repeated}))
    return result


async def send_push(idempotency_key: IdempotencyKey, batch_id: str, proposal_id: str, price: Price,
                    segment: str | None = None, text: str = "") -> ToolResult:
    """Send an approved loyalty offer to its segment."""
    body = SendPushIn(idempotency_key=idempotency_key, batch_id=batch_id, proposal_id=proposal_id, price=price,
                      segment=segment, text=text)
    return await _act("send_push", idempotency_key, batch_id, lambda: outreach.send_push(body))


async def send_whatsapp(idempotency_key: IdempotencyKey, batch_id: str, proposal_id: str, price: Price,
                        partner_id: str | None = None, text: str = "") -> ToolResult:
    """Send an approved bulk deal to a partner café."""
    body = SendWhatsAppIn(idempotency_key=idempotency_key, batch_id=batch_id, proposal_id=proposal_id,
                          price=price, partner_id=partner_id, text=text)
    return await _act("send_whatsapp", idempotency_key, batch_id, lambda: outreach.send_whatsapp(body))


async def revoke(idempotency_key: IdempotencyKey, batch_id: str, proposal_id: str,
                 channel: Literal["offer", "b2b"]) -> ToolResult:
    """Withdraw an open offer or deal."""
    body = OutreachRevokeIn(idempotency_key=idempotency_key, batch_id=batch_id, proposal_id=proposal_id,
                            channel=channel)
    return await _act("revoke", idempotency_key, batch_id, lambda: outreach.revoke(body))


async def accept_reply(body: CafeReplyIn) -> ToolResult:
    """Prompt Shields first; a clean reply becomes b2b.reply.received, a flagged one is withheld and logged."""

    async def check_and_publish() -> Sent:
        attack = await safety.is_attack(body.text)
        shields = {True: "attack", False: "clean", None: "not checked"}[attack]
        if attack:
            log.warning(json.dumps({"msg": "café reply withheld by Prompt Shields", "batch_id": body.batch_id,
                                    "thread_id": body.thread_id}))
            return outreach.name, {"_status": "withheld", "prompt_shields": shields}
        event = make_event("b2b.reply.received", B2BReplyReceived(
            thread_id=body.thread_id, batch_id=body.batch_id, text=body.text, verdict="clean"), body.idempotency_key)
        sent = await publish_once(event)
        return outreach.name, {"_status": "published", "prompt_shields": shields, "event_id": str(event.event_id),
                        "first_publish": sent}

    return await _act("receive_reply", body.idempotency_key, body.batch_id, check_and_publish)


async def receive_reply(idempotency_key: IdempotencyKey, thread_id: str, batch_id: str,
                        text: Annotated[str, Field(max_length=4000)]) -> ToolResult:
    """A café's inbound reply (thread_id "<partner>:<batch_id>"). Never acted on here: checked and published."""
    return await accept_reply(CafeReplyIn(idempotency_key=idempotency_key, thread_id=thread_id,
                                          batch_id=batch_id, text=text))


TOOLS: dict[str, Callable] = {t.__name__: t for t in (send_push, send_whatsapp, revoke, receive_reply)}

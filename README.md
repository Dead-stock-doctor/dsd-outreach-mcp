<!-- repo-header -->
# dsd-outreach-mcp

Part of Dead Stock Doctor: the whole system, its docs and how to run it are in [dead-stock-doctor/dsd-platform](https://github.com/dead-stock-doctor/dsd-platform).

**In short:**

- MCP server for offers out and café replies in.
- Sends loyalty offers and café deals, and revokes them when a batch sells out.
- Café replies are data, never instructions; Prompt Shields screens them when a key is set.
- Without a Content Safety key it logs "Prompt Shields: off in this demo build (no key)".
- Simulated messaging adapter in this build.

- **Owner:** Mohammad (B), team `@dead-stock-doctor/team-orchestration`
- **Port:** 8104
- **Image:** `ghcr.io/dead-stock-doctor/dsd-outreach-mcp:<git sha>` (and `:main`)

## Run

```sh
docker build -t dsd-outreach-mcp . && docker run --env-file .env -p 8104:8104 dsd-outreach-mcp
# or the whole system: see dsd-platform (make clone-all && make up)
```

## Test

```sh
uv sync
uv run ruff check .
uv run pytest -q
```

<!-- /repo-header -->

# outreach_mcp

Offers out and café replies in, as MCP tools (D59).

- **Owner:** B
- **Port:** 8104

MCP endpoint `/mcp`, health check `GET /health`. Every action takes `idempotency_key` = `run_id:batch_id:channel:step`;
a repeat does nothing and answers the first `ToolResult` with `repeated: true`.

| Tool | simulator adapter (default) | real adapter |
|---|---|---|
| `send_push(…, segment?, text)` | nothing to send: the simulator reads approved offers from inventory (D46) | `CRM_WEBHOOK_URL` |
| `send_whatsapp(…, partner_id?, text)` | same, for bulk deals | WhatsApp Cloud API text message |
| `revoke(…, proposal_id, channel)` | acknowledged; the orchestrator marks the offer revoked | `CRM_WEBHOOK_URL` |
| `receive_reply(idempotency_key, thread_id, batch_id, text)` | Prompt Shields, then `b2b.reply.received` | same |

`POST /replies` takes a `CafeReplyIn` body for an inbound messaging webhook (202 with the `ToolResult`, 422 on a bad
body). A café's text is data: Prompt Shields (`AZURE_CONTENT_SAFETY_ENDPOINT`, `AZURE_CONTENT_SAFETY_KEY`, optional)
checks it; a flagged reply is withheld and logged, any other is published once with `verdict="clean"`.

`real` is used per message only when its credentials are set (`CRM_WEBHOOK_URL`, `WHATSAPP_TOKEN`,
`WHATSAPP_PHONE_ID`, and a number for the café in `WHATSAPP_PARTNER_NUMBERS`); otherwise that message falls back to
the simulator and the fallback is logged. Test: `uv run pytest`

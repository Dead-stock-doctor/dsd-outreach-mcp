"""Where outreach goes. The simulator needs nothing sent: it reads approved offers and deals from inventory (D46).
Real channels: a CRM webhook for push offers and revocations, the WhatsApp Cloud API for café deals."""
import logging
from typing import Any

import httpx

from dsd_contracts.api import OutreachRevokeIn, SendPushIn, SendWhatsAppIn

from .settings import Settings

log = logging.getLogger("outreach_mcp")
SIMULATED = {"delivered_by": "simulator, from the proposal in inventory (D46)"}
Sent = tuple[str, dict[str, Any]]  # (adapter used, detail)


class Outreach:
    def __init__(self, settings: Settings, http: httpx.AsyncClient) -> None:
        self._s, self._http = settings, http

    @property
    def name(self) -> str:
        return self._s.outreach_adapter

    def _fallback(self, tool: str, missing: str) -> Sent:
        log.warning(f"OUTREACH_ADAPTER=real but {missing} is not set: {tool} goes to the simulator")
        return "simulator", SIMULATED

    async def _crm(self, kind: str, body: dict[str, Any]) -> Sent:
        headers = {"Idempotency-Key": body["idempotency_key"]}
        if self._s.crm_webhook_token:
            headers["Authorization"] = f"Bearer {self._s.crm_webhook_token}"
        response = await self._http.post(self._s.crm_webhook_url, json={"type": kind, **body}, headers=headers)
        response.raise_for_status()
        return "real", {"crm_status": response.status_code}

    async def send_push(self, body: SendPushIn) -> Sent:
        if self.name != "real":
            return "simulator", SIMULATED
        if not self._s.crm_webhook_url:
            return self._fallback("send_push", "CRM_WEBHOOK_URL")
        return await self._crm("push", body.model_dump(mode="json"))

    def _number(self, body: SendWhatsAppIn) -> str | None:
        numbers = self._s.whatsapp_partner_numbers
        if body.partner_id:
            return numbers.get(body.partner_id)
        # The B2B agent names its café by id in the message (D46).
        return next((n for partner, n in numbers.items() if partner in body.text), None)

    async def send_whatsapp(self, body: SendWhatsAppIn) -> Sent:
        if self.name != "real":
            return "simulator", SIMULATED
        if not (self._s.whatsapp_token and self._s.whatsapp_phone_id):
            return self._fallback("send_whatsapp", "WHATSAPP_TOKEN or WHATSAPP_PHONE_ID")
        if (to := self._number(body)) is None:
            return self._fallback("send_whatsapp", "a WHATSAPP_PARTNER_NUMBERS entry for this café")
        response = await self._http.post(
            f"{self._s.whatsapp_api_url.rstrip('/')}/{self._s.whatsapp_phone_id}/messages",
            headers={"Authorization": f"Bearer {self._s.whatsapp_token}"},
            json={"messaging_product": "whatsapp", "to": to, "type": "text",
                  "text": {"preview_url": False, "body": body.text or f"Bulk offer: {body.price:.2f}"}},
        )
        response.raise_for_status()
        message_ids = [m.get("id") for m in response.json().get("messages", [])]
        return "real", {"whatsapp_message_ids": message_ids}

    async def revoke(self, body: OutreachRevokeIn) -> Sent:
        if self.name != "real":
            return "simulator", SIMULATED | {"note": "the orchestrator marks the offer revoked"}
        if not self._s.crm_webhook_url:
            return self._fallback("revoke", "CRM_WEBHOOK_URL")
        return await self._crm("revoke", body.model_dump(mode="json"))

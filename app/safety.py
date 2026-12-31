"""Azure AI Content Safety Prompt Shields on café text (document attacks), when configured. Same check as b2b_agent."""
import logging

import httpx

from .settings import settings

log = logging.getLogger("outreach_mcp")
API_VERSION = "2024-09-01"
TIMEOUT_S = 3


def enabled() -> bool:
    return bool(settings.azure_content_safety_endpoint and settings.azure_content_safety_key)


def log_status() -> None:
    """One line at start-up, so a demo without a key says so instead of skipping the check silently."""
    if enabled():
        log.info("Prompt Shields: on")
    else:
        log.warning("Prompt Shields: off in this demo build (no AZURE_CONTENT_SAFETY_ENDPOINT/KEY); "
                    "café text is still treated as data only")


async def is_attack(text: str) -> bool | None:
    """True or False from Prompt Shields; None when not configured or unavailable. Either way the text stays data."""
    if not enabled():
        return None
    url = f"{settings.azure_content_safety_endpoint.rstrip('/')}/contentsafety/text:shieldPrompt"
    try:
        async with httpx.AsyncClient(timeout=TIMEOUT_S) as c:
            r = await c.post(url, params={"api-version": API_VERSION},
                             headers={"Ocp-Apim-Subscription-Key": settings.azure_content_safety_key},
                             json={"userPrompt": "", "documents": [text]})
            r.raise_for_status()
            return any(d.get("attackDetected") for d in r.json().get("documentsAnalysis", []))
    except (httpx.HTTPError, ValueError) as e:
        log.warning(f"prompt shields unavailable ({type(e).__name__})")
        return None

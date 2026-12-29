"""Settings for outreach_mcp, read from the environment (see .env.example)."""
from typing import Literal

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    env: str = "dev"
    log_level: str = "INFO"
    redis_url: str = "redis://redis:6379/0"
    # simulator (default): the simulator reads offers and deals from inventory (D46), so nothing is sent.
    # real: push and revocations go to CRM_WEBHOOK_URL, café deals to the WhatsApp Cloud API. Each is used only
    # when its credentials are set; otherwise that message falls back to the simulator and the fallback is logged.
    outreach_adapter: Literal["simulator", "real"] = "simulator"
    crm_webhook_url: str = ""
    crm_webhook_token: str = ""  # secret
    whatsapp_token: str = ""  # secret
    whatsapp_phone_id: str = ""
    whatsapp_api_url: str = "https://graph.facebook.com/v21.0"
    # partner_id -> WhatsApp number, as JSON: {"cafe-blue": "919800000000"}
    whatsapp_partner_numbers: dict[str, str] = {}
    # Azure AI Content Safety Prompt Shields on café replies. Optional: without it the text is still only data.
    azure_content_safety_endpoint: str = ""
    azure_content_safety_key: str = ""


settings = Settings()

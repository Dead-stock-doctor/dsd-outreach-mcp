import logging

from app import safety
from app.settings import settings


def test_off_without_key_says_so(monkeypatch, caplog):
    monkeypatch.setattr(settings, "azure_content_safety_endpoint", "")
    monkeypatch.setattr(settings, "azure_content_safety_key", "")
    with caplog.at_level(logging.INFO, logger=safety.log.name):
        safety.log_status()
    assert not safety.enabled()
    assert "Prompt Shields: off in this demo build" in caplog.text


def test_on_with_endpoint_and_key(monkeypatch, caplog):
    monkeypatch.setattr(settings, "azure_content_safety_endpoint", "https://example.invalid")
    monkeypatch.setattr(settings, "azure_content_safety_key", "k")
    with caplog.at_level(logging.INFO, logger=safety.log.name):
        safety.log_status()
    assert safety.enabled()
    assert "Prompt Shields: on" in caplog.text

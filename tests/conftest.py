import pytest

from app.logic.config import config


@pytest.fixture(autouse=True)
def setup_config(monkeypatch):
    """Set deterministic config values for all tests (independent of host .env)."""
    # Dashboard URLs — required by TeamsService.create_message
    monkeypatch.setattr(config.services.dashboard, "url", "http://dashboard.test")
    monkeypatch.setattr(config.services.dashboard, "help_url", "http://help.test")

    # Force demo mode so no test ever hits a real external service
    monkeypatch.setattr(config.services._root, "demo_mode", True)

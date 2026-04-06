import pytest


@pytest.fixture(autouse=True)
def setup_config(monkeypatch):
    """Set demo config variables for all tests to protect dev env."""

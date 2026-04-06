"""Tests for the ReleaseCheckForm UI Component."""

from unittest.mock import MagicMock

from app.web.components.release_check_form import ReleaseCheckForm


def test_release_check_form_initialization():
    """Test that the ReleaseCheckForm component initializes correctly."""
    mock_log_area = MagicMock()

    # We must instantiate NiceGUI elements within an active context or just verify they don't break.
    # NiceGUI allows instantiating headless elements for basic state checks.
    form = ReleaseCheckForm()
    form.log_area = mock_log_area

    assert form.log_area == mock_log_area
    assert hasattr(form, "project_key")
    assert hasattr(form, "release_prefix")
    assert hasattr(form, "btn")

    # Assert reactive states are properly scoped
    assert form.project_key.value == "ET"
    assert form.release_prefix.value == "H3"

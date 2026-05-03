"""Tests for the Teams Service."""

from unittest.mock import MagicMock

import pytest

from app.logic.models.teams_card import TeamsMessage
from app.logic.services.teams import TeamsMessageContext, TeamsService


@pytest.fixture
def teams_service():
    """Returns an instance of TeamsService with mock dependencies."""
    mock_ldap = MagicMock()
    mock_logger = MagicMock()
    return TeamsService(ldap_service=mock_ldap, logger=mock_logger)


def test_create_message_valid_pydantic_schema(teams_service):
    """Test that TeamsService generates a valid TeamsMessage Pydantic instance."""
    context = TeamsMessageContext(
        card_data={
            "description": "Mock Description",
            "project": {"name": "Test Project", "avatar": "data:image/png;base64,mock"},
            "release": {"name": "R1", "startDateUtc": None, "url": "http://jira/xyz"},
            "properties": [{"title": "Missing PSRV", "value": "10"}],
        },
        tickets_by_assignee_rows=[],
        entities=[],
        tagged_people_text_block="Mock Reviewers",
        reply_to_message_id="mock-msg-id",
        execution_id="mock-exec",
    )

    message = teams_service.create_message(context)

    assert isinstance(message, TeamsMessage)

    # Assert JSON dumps bypass aliases properly without failure
    payload = message.model_dump(by_alias=True, exclude_none=True)

    expected_attachments_count = 3
    assert payload["type"] == "message"
    assert len(payload["attachments"]) == expected_attachments_count

    # Check that main card rendered facts
    main_card = payload["attachments"][0]
    assert main_card["contentType"] == "application/vnd.microsoft.card.adaptive"

    # The actual adaptive card body
    card_body = main_card["content"]["body"]
    assert card_body[1]["text"] == "Mock Description"  # This is the parsed description TextBlock

    # Ensure aliases apply properly
    assert "altText" in main_card["content"]["body"][0]["columns"][0]["items"][0]

    # Check Reply Card
    reply_card = payload["attachments"][2]
    assert reply_card["content"]["body"][0]["text"] == "mock-msg-id"

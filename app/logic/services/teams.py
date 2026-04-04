"""Teams messaging service."""

from typing import Any
from urllib.parse import urljoin

import requests
from ldap3.core.exceptions import LDAPException
from requests.adapters import HTTPAdapter, Retry

from app.logic.config import config
from app.logic.services.ldap import LdapService
from app.logic.utils.logger import ProgressLogger


class TeamsService:
    """Service to handle interactions with MS Teams via PowerAutomate."""

    def __init__(self, ldap_service: LdapService, logger: ProgressLogger) -> None:
        """Initialize the TeamsService.

        Args:
            ldap_service: Directory service for looking up users.
            logger: Tool for logging actions.
        """
        self.ldap_service = ldap_service
        self.logger = logger

    def tickets_list_to_formatted_string(self, ticket_ids: list[str], *, with_link: bool = False) -> str:  # noqa: PLR6301
        """Format a list of tickets into a string.

        Returns:
            The formatted string.
        """
        return (
            ", ".join(
                [
                    f"[{ticket_id}]({urljoin(config.services.jira.base_url, f'browse/{ticket_id}')})"
                    if with_link
                    else f"{ticket_id}"
                    for ticket_id in ticket_ids
                ],
            )
            if ticket_ids
            else ""
        )

    def create_table_row(self, assignee: Any, assignee_data: dict[str, Any]) -> dict[str, Any]:
        """Create a table row for the assignee data.

        Args:
            assignee: The assignee object.
            assignee_data: The data for the assignee.

        Returns:
            The table row dictionary.
        """
        return {
            "type": "TableRow",
            "cells": [
                {
                    "type": "TableCell",
                    "items": [
                        {
                            "type": "TextBlock",
                            "text": assignee.displayName,
                            "wrap": "true",
                        },
                    ],
                    "style": "accent",
                },
                {
                    "type": "TableCell",
                    "items": [
                        {
                            "type": "TextBlock",
                            "text": self.tickets_list_to_formatted_string(assignee_data["missing_psrv"]),
                            "wrap": "true",
                        },
                    ],
                    "style": "accent",
                },
                {
                    "type": "TableCell",
                    "items": [
                        {
                            "type": "TextBlock",
                            "text": self.tickets_list_to_formatted_string(
                                list(
                                    set(
                                        assignee_data["missing_jira"] + assignee_data["invalid_fix_versions"],
                                    ),
                                ),
                            ),
                            "wrap": "true",
                        },
                    ],
                    "style": "accent",
                },
                {
                    "type": "TableCell",
                    "items": [
                        {
                            "type": "TextBlock",
                            "text": self.tickets_list_to_formatted_string(assignee_data["disabled_change_requests"]),
                            "wrap": "true",
                        },
                    ],
                    "style": "accent",
                },
                {
                    "type": "TableCell",
                    "items": [
                        {
                            "type": "TextBlock",
                            "text": self.tickets_list_to_formatted_string(assignee_data["invalid_h3_packages"]),
                            "wrap": "true",
                        },
                    ],
                    "style": "accent",
                },
                {
                    "type": "TableCell",
                    "items": [
                        {
                            "type": "TextBlock",
                            "text": self.tickets_list_to_formatted_string(assignee_data["unready"]),
                            "wrap": "true",
                        },
                    ],
                    "style": "accent",
                },
            ],
        }

    def entity_already_exists(self, entities: list[dict[str, Any]], new_entity: dict[str, Any]) -> bool:  # noqa: PLR6301
        """Check if an entity with the same mentioned ID already exists in the list.

        Args:
            entities: Existing entities list.
            new_entity: New entity to check.

        Returns:
            True if it exists, False otherwise.
        """
        return any(
            entity.get("mentioned", {}).get("id") == new_entity.get("mentioned", {}).get("id") for entity in entities
        )

    def create_mention_entity(self, display_name: str, upn: str) -> dict[str, Any]:  # noqa: PLR6301
        """Create a mention entity for Teams messaging.

        Args:
            display_name: The display name.
            upn: The user principal name.

        Returns:
            The mention entity dictionary.
        """
        return {
            "type": "mention",
            "text": f"<at>{display_name}</at>",
            "mentioned": {
                "id": upn,
                "name": display_name,
            },
        }

    def add_entity_to_tagged_people(
        self,
        entity: dict[str, Any],
        entities: list[dict[str, Any]],
        tagged_people_text_block: str,
    ) -> str:
        """Add entity to the tagged people list if it doesn't already exist.

        Args:
            entity: The entity to add.
            entities: The list of entities.
            tagged_people_text_block: The text block containing tags.

        Returns:
            The updated tagged people text block.
        """
        if not self.entity_already_exists(entities, entity):
            if tagged_people_text_block:
                tagged_people_text_block += ", "

            entities.append(entity)
            tagged_people_text_block += f"{entity['text']}"

        return tagged_people_text_block

    def add_display_name_to_tagged_people(self, display_name: str, tagged_people_text_block: str) -> str:  # noqa: PLR6301
        """Add display name to tagged people text block if not already present.

        Args:
            display_name: The display name.
            tagged_people_text_block: The text block.

        Returns:
            The updated tagged people text block.
        """
        if display_name not in tagged_people_text_block:
            if tagged_people_text_block:
                tagged_people_text_block += ", "
            tagged_people_text_block += display_name
        return tagged_people_text_block

    def get_upn_from_email(self, email_address: str) -> str | None:
        """Get the User Principal Name from Active Directory via email.

        Args:
            email_address: The email to search.

        Returns:
            The UPN if found, else None.
        """
        upn = None

        search_result = self.ldap_service.get_users_by_email(email_address)
        first_user = search_result[0] if search_result else None

        if first_user:
            upn = first_user["userPrincipalName"]

        return upn

    def process_ticket_reviewer(
        self,
        reviewer: Any,
        entities: list[dict[str, Any]],
        tagged_people_text_block: str,
    ) -> str:
        """Process QC assignee or code reviewer for a ticket.

        Args:
            reviewer: The reviewer object.
            entities: The current mention entities.
            tagged_people_text_block: The text block.

        Returns:
            The updated tagged people text block.
        """
        if not reviewer:
            return tagged_people_text_block

        try:
            reviewer_upn = self.get_upn_from_email(reviewer.emailAddress)
            if reviewer_upn:
                entity = self.create_mention_entity(reviewer.displayName, reviewer_upn)
                tagged_people_text_block = self.add_entity_to_tagged_people(entity, entities, tagged_people_text_block)
            else:
                self.logger.log(f"No user was found on the AD for email {reviewer.emailAddress}.")
                tagged_people_text_block = self.add_display_name_to_tagged_people(
                    reviewer.displayName,
                    tagged_people_text_block,
                )

        except LDAPException:
            # We assume the caller handles or ignores the specific LDAP exception logging if needed,
            # or we log it here. The original code logged "Unable to get UPN from AD."
            self.logger.log("Unable to get UPN from AD.")

        return tagged_people_text_block

    def create_message(  # noqa: PLR6301
        self,
        card_data: dict,
        tickets_by_assignee_rows: list,
        entities: list,
        tagged_people_text_block: str,
        reply_to_message_id: str,
        execution_id: str | None = None,
    ) -> dict[str, Any]:
        """Create the Teams message dictionary.

        Args:
            card_data: Card metadata.
            tickets_by_assignee_rows: Rows of tickets grouped by assignee.
            entities: Teams mentioned entities.
            tagged_people_text_block: Mentions string block.
            reply_to_message_id: Original message ID if any.
            execution_id: ID of the execution for the report link.

        Returns:
            The full JSON dictionary to send to MS Teams.
        """
        release_name_text = f"{card_data['project']['name']} - {card_data['release']['name']}"

        if card_data["release"]["startDateUtc"]:
            start_date_text = f"Created {card_data['release']['startDateUtc']:%Y/%m/%d}"
        else:
            start_date_text = "No start date"

        return {
            "type": "message",
            "attachments": [
                {
                    "contentType": "application/vnd.microsoft.card.adaptive",
                    "contentUrl": "null",
                    "content": {
                        "type": "AdaptiveCard",
                        "body": [
                            {
                                "type": "ColumnSet",
                                "columns": [
                                    {
                                        "type": "Column",
                                        "items": [
                                            {
                                                "type": "Image",
                                                "style": "Person",
                                                "url": f"{card_data['project']['avatar']}",
                                                "altText": release_name_text,
                                                "size": "Small",
                                            },
                                        ],
                                        "width": "auto",
                                    },
                                    {
                                        "type": "Column",
                                        "items": [
                                            {
                                                "type": "TextBlock",
                                                "weight": "Bolder",
                                                "text": release_name_text,
                                                "wrap": "true",
                                            },
                                            {
                                                "type": "TextBlock",
                                                "spacing": "None",
                                                "text": start_date_text,
                                                "isSubtle": "true",
                                                "wrap": "true",
                                            },
                                        ],
                                        "width": "stretch",
                                    },
                                ],
                            },
                            {
                                "type": "TextBlock",
                                "text": f"{card_data['description']}",
                                "wrap": "true",
                            },
                            {
                                "type": "FactSet",
                                "facts": card_data["properties"],
                            },
                            {
                                "type": "TextBlock",
                                "text": tagged_people_text_block,
                                "wrap": "true",
                            },
                        ],
                        "actions": [
                            {
                                "type": "Action.OpenUrl",
                                "title": "View Jira release",
                                "url": card_data["release"]["url"],
                            },
                            {
                                "type": "Action.OpenUrl",
                                "title": "Open dashboard",
                                "url": config.services.dashboard.url,
                            },
                            {
                                "type": "Action.OpenUrl",
                                "title": "Help",
                                "url": config.services.dashboard.help_url,
                            },
                        ]
                        + (
                            [
                                {
                                    "type": "Action.OpenUrl",
                                    "title": "View Full Report",
                                    "url": f"{config.services.dashboard.url}/?tab=history&id={execution_id}",
                                },
                            ]
                            if execution_id
                            else []
                        ),
                        "msteams": {
                            "width": "Full",
                            "entities": entities,
                        },
                        "$schema": "https://adaptivecards.io/schemas/adaptive-card.json",
                        "version": "1.5",
                    },
                },
                {
                    "contentType": "application/vnd.microsoft.card.adaptive",
                    "contentUrl": "null",
                    "content": {
                        "type": "AdaptiveCard",
                        "body": [
                            {
                                "type": "TextBlock",
                                "text": release_name_text,
                                "wrap": "true",
                            },
                            {
                                "type": "Table",
                                "columns": [
                                    {
                                        "width": 1,
                                    }
                                    for _ in range(6)  # Hardcoded 6 columns based on headers
                                ],
                                "rows": tickets_by_assignee_rows,
                            },
                        ],
                        "msteams": {
                            "width": "Full",
                        },
                        "$schema": "https://adaptivecards.io/schemas/adaptive-card.json",
                        "version": "1.5",
                    },
                },
                {
                    "contentType": "application/vnd.microsoft.card.adaptive",
                    "contentUrl": "null",
                    "content": {
                        "type": "AdaptiveCard",
                        "body": [
                            {
                                "type": "TextBlock",
                                "text": f"{reply_to_message_id}",
                                "wrap": "true",
                            },
                        ],
                        "$schema": "https://adaptivecards.io/schemas/adaptive-card.json",
                        "version": "1.5",
                    },
                },
            ],
        }

    def send_message(self, message: dict) -> None:
        """Send the message to the Teams channel."""
        self.logger.log("Sending the message on the Teams channel... ", nl=False)

        with requests.Session() as s:
            retries = Retry(
                total=5,
                backoff_factor=0.1,
                allowed_methods={"GET", "POST"},
                status_forcelist=[408, 429, 500, 502, 503, 504],
            )

            s.mount("https://", HTTPAdapter(max_retries=retries))

            r = s.post(
                url=f"{config.services.teams.workflow.host}/"
                f"powerautomate/automations/direct/workflows/"
                f"{config.services.teams.workflow.id}/"
                f"triggers/manual/paths/invoke",
                json=message,
                params={
                    "api-version": config.services.teams.workflow.api_version,
                    "sp": "/triggers/manual/run",
                    "sv": "1.0",
                    "sig": config.services.teams.workflow.signature,
                },
            )

            r.raise_for_status()

        self.logger.log("Done!")
